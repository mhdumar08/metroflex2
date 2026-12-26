"""FastAPI/ASGI security layer: small request bodies, persistent admission, safe telemetry."""
import logging
from uuid import uuid4
from fastapi.exceptions import RequestValidationError
from fastapi.exception_handlers import http_exception_handler, request_validation_exception_handler
from starlette.exceptions import HTTPException
from starlette.responses import JSONResponse
from starlette.datastructures import MutableHeaders
from starlette.concurrency import run_in_threadpool
from security_rules import operation,MAX_BODY
from security_service import admit_peer,record_event,ref,current_state,security_secret

logger=logging.getLogger("metroflex.security")

class SecurityMiddleware:
    def __init__(self,app): self.app=app

    async def __call__(self,scope,receive,send):
        if scope["type"]!="http" or scope["method"]=="OPTIONS":
            return await self.app(scope,receive,send)
        op=operation(scope["path"],scope["method"])
        if op is None: return await self.app(scope,receive,send)
        state=scope.setdefault("state",{})
        peer=(scope.get("client") or ("unknown",0))[0]
        state.update(operation=op,request_id=str(uuid4()),client_ref=ref("peer",peer)[:20])
        context_token=current_state.set(state)
        started=False
        async def audit(status):
            try: await run_in_threadpool(record_event,state,status)
            except Exception:
                # A committed booking/payment must not be reported as failed due to telemetry.
                logger.warning("Security event persistence failed; request ID %s",state["request_id"])
        async def wrapped_send(message):
            nonlocal started
            if message["type"]=="http.response.start":
                headers=MutableHeaders(scope=message)
                headers["X-Request-ID"]=state["request_id"]
                headers["Cache-Control"]="no-store"
                headers["X-Content-Type-Options"]="nosniff"
                headers["Referrer-Policy"]="no-referrer"
                headers["X-Frame-Options"]="DENY"
                await audit(message["status"])
                started=True
            await send(message)
        async def reject(status,detail,headers=None):
            return await JSONResponse({"detail":detail},status_code=status,headers=headers)(scope,receive,wrapped_send)
        try:
            try: await run_in_threadpool(admit_peer,state,peer)
            except HTTPException as exc: return await reject(exc.status_code,exc.detail,exc.headers)
            if scope["method"] in ("POST","PUT","PATCH"):
                lengths=[v for k,v in scope["headers"] if k==b"content-length"]
                if lengths:
                    try:
                        if len(lengths)!=1 or not lengths[0].isdigit(): raise ValueError
                        length=int(lengths[0])
                    except ValueError: return await reject(400,"Invalid content length")
                    if length>MAX_BODY: return await reject(413,"Request body too large")
                body=bytearray()
                while True:
                    message=await receive()
                    if message["type"]=="http.disconnect": return
                    if len(body)+len(message.get("body",b""))>MAX_BODY:
                        return await reject(413,"Request body too large")
                    body.extend(message.get("body",b""))
                    if not message.get("more_body",False): break
                delivered=False
                async def replay():
                    nonlocal delivered
                    if not delivered:
                        delivered=True
                        return {"type":"http.request","body":bytes(body),"more_body":False}
                    return await receive()
                await self.app(scope,replay,wrapped_send)
            else:
                await self.app(scope,receive,wrapped_send)
        except Exception:
            if not started: await audit(500)
            raise
        finally:
            current_state.reset(context_token)

def install_security(app):
    security_secret()
    if getattr(app.state,"security_installed",False): return
    app.state.security_installed=True
    app.add_middleware(SecurityMiddleware)
    old_http=app.exception_handlers.get(HTTPException,http_exception_handler)
    old_validation=app.exception_handlers.get(RequestValidationError,request_validation_exception_handler)
    @app.exception_handler(HTTPException)
    async def capture_http(request,exc):
        if request.scope.get("state",{}).get("operation"):
            request.scope["state"]["safe_detail"]=exc.detail
        return await old_http(request,exc)
    @app.exception_handler(RequestValidationError)
    async def capture_validation(request,exc):
        if request.scope.get("state",{}).get("operation"):
            return JSONResponse({"detail":"Invalid request data"},status_code=422)
        return await old_validation(request,exc)
