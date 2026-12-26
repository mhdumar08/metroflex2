# MetroFlex Phase 6: station and fare data

This package adds the data import and read-only quote APIs to your existing FastAPI + SQLAlchemy + PostgreSQL project. It does not replace main.py, database.py, models.py, .env, or init_db.py.

## Install

1. Extract this ZIP into your MetroFlex project root (for example F:\MetroFlex). The included backend and data directories should merge with the existing directories.
2. Open PowerShell in VS Code and run:

       cd F:\MetroFlex\backend
       .\.venv\Scripts\Activate.ps1
       python -m unittest test_fare_data -v
       python seed_data.py

3. Open main.py, add these two lines at the END of the file, and save:

       from fares_api import router as fares_router
       app.include_router(fares_router)

4. Restart Uvicorn if it does not automatically reload:

       python -m uvicorn main:app --reload

5. Visit http://127.0.0.1:8000/docs. Four new routes are documented: GET /stations, GET /stations/{station_id}, GET /fares, and POST /fares/recalculate.

## Example quote

From GET /stations, locate the integer IDs for Airport (MF001), Guindy (MF005), and Central Metro (MF014). The MF codes are MetroFlex-specific; SQL-generated IDs may differ.

In POST /fares/recalculate, submit the actual IDs and fare_type=discounted. Example if the IDs are 1, 5, 14:

    {
      "source_id": 1,
      "original_destination_id": 5,
      "new_destination_id": 14,
      "fare_type": "discounted"
    }

The response should show original_fare_paise=2400, revised_fare_paise=3200, difference_paise=800 and additional_payment_paise=800. This is a quote, not a ticket update or payment.

## Source and validation

Source: the two supplied one-page CMRL PDFs, cmrl_standard_fares.pdf and cmrl_discounted_fares.pdf. Both matrices contain 51 rows and 51 columns; all 2,601 cell values per matrix were extracted twice (layout text and numeric PDF word coordinates), matched across extraction methods, and compared. Both matrices are symmetric and the discounted value for every cell equals exactly four fifths of the standard fare.

The 51 diagonal cells are intentionally excluded because the existing Fare model prohibits same-station journeys. Each CSV therefore contains 2,550 directed pairs. All prices are integer paise. The seed validates both CSVs but stores only standard fares in the existing fares table; the discounted choice is calculated on demand. No schema change or duplicate fare table is necessary. The chart includes 10 Phase II Porur–Poonamallee stations. The line labels are internal classifications. Station names follow the chart with capitalization normalized; codes MF001–MF051 are internal, not official identifiers. The is_active flag means offered in this prototype, not a verified real-time service status. Live service availability and fares require separate operator verification.

The importer is transactional and repeatable. It refuses conflicting existing station or fare values rather than overwriting them. No payment is made and no actual CMRL ticket is issued. Refund amounts are only proposed, subject to policy and journey-state checks in later phases.

## Tests

Data validation and fare arithmetic: 8 local tests passed. Backend files compile. Actual PostgreSQL import and HTTP endpoint integration must be tested in your local environment with your existing database/models and installed packages.
