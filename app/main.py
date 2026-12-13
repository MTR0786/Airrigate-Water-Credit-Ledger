from fastapi import FastAPI
from app.errors import APIError, api_error_handler
from app.routes.accounts import router as accounts_router
from app.routes.batches import router as batches_router
from app.routes.transfers import router as transfers_router
from app.routes.retirements import router as retirements_router
from app.routes.balances import router as balances_router
from app.routes.batch_queries import router as batch_queries_router
from app.routes.audit import router as audit_router
from fastapi.exceptions import RequestValidationError
from app.errors import validation_error_handler

app = FastAPI(title="Airrigate Water Credit Ledger")



app.include_router(accounts_router)
app.include_router(batches_router)
app.include_router(transfers_router)
app.include_router(retirements_router)
app.include_router(balances_router)
app.include_router(batch_queries_router)
app.include_router(audit_router)


app.add_exception_handler( RequestValidationError, validation_error_handler)
app.add_exception_handler(APIError, api_error_handler)


@app.get("/")
def home():
    return {"message": "Welcome to Airrigate"}


# python -m uvicorn app.main:app --reload