from dotenv import load_dotenv
load_dotenv()
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from auth.signup import router as signup_router
from auth.login import router as login_router
from auth.profile import router as profile_router
from documents.upload import router as document_router
from auth.refresh import router as refresh_router
from auth.verify_email import router as verify_router
from auth.forgot_password import router as forgot_router
from auth.reset_password import router as reset_router
from documents.download import router as download_router
from health.health_api import router as health_router
from scheduler.health_scheduler import start_health_scheduler
from health.vital_snapshot_api import router as vital_snapshot_router
from documents.id_cards_api import router as id_cards_router
from documents.health_reports import router as health_reports_router
from documents.prescriptions import router as prescriptions_router
from documents.medical_bills import router as bills_router
from documents.passports import router as passports_router
from documents.insurance_documents import router as insurance_router
from documents.warranty_documents import router as warranty_router
from documents.tax_documents import router as tax_router


from documents.receipts import router as receipts_router
from documents.test_upload import router as test_upload_router


app = FastAPI()

# CORS middleware for frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(signup_router, prefix="/auth")
app.include_router(login_router, prefix="/auth")
app.include_router(profile_router, prefix="/auth")
app.include_router(document_router, prefix="/documents")
app.include_router(refresh_router, prefix="/auth")
app.include_router(verify_router, prefix="/auth")
app.include_router(forgot_router, prefix="/auth")
app.include_router(reset_router, prefix="/auth")
app.include_router(download_router, prefix="/documents")
app.include_router(health_router)
app.include_router(vital_snapshot_router)
start_health_scheduler()
app.include_router(id_cards_router)
app.include_router(health_reports_router)
app.include_router(prescriptions_router)
app.include_router(bills_router)
app.include_router(passports_router)
app.include_router(insurance_router)
app.include_router(warranty_router)
app.include_router(tax_router)
app.include_router(receipts_router)
app.include_router(test_upload_router, prefix="/documents")

# Mount static files (FOR TESTING ONLY)
app.mount("/static", StaticFiles(directory="static"), name="static")

@app.get("/")
def home():
    return {"message": "Auth API is running"}

@app.get("/ocr-test")
def ocr_test():
    """Serve OCR test page (FOR TESTING ONLY)"""
    return FileResponse("static/ocr_test.html")
