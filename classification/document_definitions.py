DOCUMENT_DEFINITIONS = {
    "health_report": {
        "description": "Medical/clinical health report containing patient health information, symptoms, diagnoses, and treatment plans.",
        "examples": [
            "Patient Name: Rajesh Kumar, Patient ID: MRN-2024-00123, Date of Birth: 15-08-1985, Hospital: Apollo Hospitals, Diagnosis: Coronary artery disease, Treatment: Prescribed medications",
            "Medical Report - AIIMS Delhi, Patient: Meena Patel, Symptoms: Fever, cough, Test Results: COVID-19 Positive, Treatment: Home isolation, Follow-up: After 7 days"
        ],
        "fields": [
            "patient_name",
            "patient_id",
            "date_of_birth",
            "gender",
            "date_of_examination",
            "hospital_name",
            "doctor_name",
            "symptoms",
            "diagnostic_findings",
            "test_results",
            "diagnoses",
            "treatment_plan",
            "follow_up_instructions",
            "clinician_signature"
        ]
    },
    "prescription": {
        "description": "Doctor's medication prescription with dosage, frequency, and administration instructions.",
        "examples": [
            "Dr. Sharma's Clinic, Patient: Amit Kumar, Age: 35, Rx: Dolo 650mg - 1 tablet twice daily, Azithromycin 500mg - once daily, Refill: None, Signature: Dr. Sharma",
            "Prescription: Patient: Sunita Reddy, Date: 20-10-2024, Medications: Cetirizine 10mg - 1 at night, Montelukast 10mg - 1 at night, Duration: 5 days"
        ],
        "fields": [
            "patient_name",
            "patient_age",
            "patient_gender",
            "prescription_date",
            "doctor_name",
            "doctor_registration",
            "clinic_address",
            "medications",
            "refill_instructions",
            "doctor_signature"
        ]
    },
    "bill_invoice": {
        "description": "Indian bill/invoice (utility, GST, medical bill) with itemized charges, taxes, and payment details.",
        "examples": [
            "Invoice No: INV-2024-1023, Date: 18-10-2024, Seller: Tata Power, Customer: Amit Shah, GSTIN: 27AAACT4413R1ZX, Total: ₹2360, Due Date: 30-10-2024",
            "Medical Bill: Max Hospital, Patient: Ravi Verma, Service: Consultation, Amount: ₹1500, GST: ₹270, Total: ₹1770, Payment Mode: Cash"
        ],
        "fields": [
            "invoice_number",
            "invoice_date",
            "seller_name",
            "seller_address",
            "customer_name",
            "customer_address",
            "gstin",
            "items",
            "subtotal",
            "cgst_amount",
            "sgst_amount",
            "igst_amount",
            "total_amount",
            "due_date",
            "payment_terms"
        ]
    },
    "receipt": {
        "description": "Payment acknowledgment document showing payment mode, amount, and transaction details.",
        "examples": [
            "Receipt No: RCPT-789456, Date: 19-10-2024, Payer: Sunita Reddy, Payee: Max Hospital, Amount: ₹1500, Mode: UPI, Transaction ID: TXN789456123",
            "Payment Receipt: Amazon Pay, Order ID: OD-123456, Amount: ₹2499, Payment Method: Credit Card, Status: Successful, Date: 21-10-2024"
        ],
        "fields": [
            "receipt_number",
            "receipt_date",
            "receipt_time",
            "payer_name",
            "payer_address",
            "payee_name",
            "payee_address",
            "purpose",
            "amount_figures",
            "amount_words",
            "payment_mode",
            "transaction_id",
            "signature"
        ]
    },
    "id_card": {
        "description": "Personal identity document (Aadhaar, Voter ID, Driving Licence) with photo, address, and unique ID number.",
        "examples": [
            "AADHAAR CARD, Name: Vikram Singh, Aadhaar No: 7894 5612 3456, Date of Birth: 12-03-1990, Address: Sector 22, Chandigarh, Photo: [Present]",
            "Driving Licence: DL No: DL-0420111234567, Name: Priya Sharma, DOB: 05-07-1988, Valid Till: 04-07-2038, Address: Mumbai"
        ],
        "fields": [
            "full_name",
            "date_of_birth",
            "gender",
            "id_number",
            "address",
            "photograph_present",      # ✅ Added: From requirements
            "signature_present",       # ✅ Added: From requirements
            "issuing_authority",       # ✅ Added: From requirements
            "issue_date",              # ✅ Added: For Driving License
            "validity_date",           # ✅ Added: "Validity period" from requirements
            "father_name"              # ✅ Added: For Aadhaar cards
        ]
    },
    "passport": {
        "description": "Indian passport document with personal details, photo, MRZ data, and validity information.",
        "examples": [
            "INDIAN PASSPORT, Passport No: Z1234567, Name: ANJALI MEHTA, Date of Birth: 05-07-1988, Nationality: Indian, Issue Date: 10-01-2020, Expiry: 09-01-2030",
            "Passport Details: Holder: Rajesh Kumar, Passport Number: A1234567, Place of Birth: Delhi, Issue Place: Delhi, MRZ: P<IND..."
        ],
        "fields": [
            "passport_number",
            "holders_full_name",
            "date_of_birth",
            "place_of_birth",          # ✅ Added: From requirements
            "nationality",
            "gender",
            "photograph_present",      # ✅ Added: "Photograph & signature" from requirements
            "signature_present",       # ✅ Added: "Photograph & signature" from requirements
            "date_of_issue",
            "date_of_expiry",
            "place_of_issue",
            "mrz_data",                # ✅ Added: "Machine Readable Zone (MRZ) data" from requirements
            "father_name"              # ✅ Added: "parent/spouse details" from requirements
        ]
    },
    "tax_document": {
        "description": "Government tax documents (PAN card, tax filings) for tax identification and financial reporting.",
        "examples": [
            "PAN CARD, Name: SANJAY GUPTA, PAN: ABCPG1234F, Date of Birth: 20-11-1975, Father's Name: RAMESH GUPTA, Signature: [Present]",
            "Income Tax Return: AY 2024-25, PAN: ABCDE1234F, Total Income: ₹12,50,000, Tax Paid: ₹1,87,500, Refund: ₹15,000"
        ],
        "fields": [
            "pan_number",
            "full_name",
            "date_of_birth",
            "father_name",             # ✅ Added: "Father's name (for individuals)" from requirements
            "photograph_present",      # ✅ Added: "Photograph (for individuals)" from requirements
            "signature_present",       # ✅ Added: "Signature of holder" from requirements
            "issuing_authority"        # ✅ Added: "Issuing authority" from requirements
        ]
    },
    "insurance_document": {
        "description": "Insurance policy (health, vehicle, life) with coverage details, premiums, and terms.",
        "examples": [
            "HEALTH INSURANCE POLICY, Policy No: HLT-789456-2024, Policyholder: Rahul Desai, Sum Insured: ₹5,00,000, Premium: ₹12,500, Validity: 01-01-2024 to 31-12-2024",
            "Vehicle Insurance: Policy No: VH-789456, Vehicle: Honda City, Registration: DL8CAB1234, Premium: ₹8,500, Valid From: 15-06-2024 to 14-06-2025"
        ],
        "fields": [
            "policy_number",
            "policyholder_name",       # ✅ Changed from insured_name
            "policyholder_contact",    # ✅ Added: "Owner details (address, contact)"
            "insured_members",         # ✅ Added: For health insurance
            "vehicle_number",
            "vehicle_model",           # ✅ Added: "Vehicle make/model"
            "sum_insured",             # ✅ Added: "Insured declared value (IDV)"
            "premium_amount",          # ✅ Added: "Premium & validity period"
            "policy_start_date",       # ✅ Added: "Policy start & end dates"
            "policy_end_date",         # ✅ Added: "Policy start & end dates"
            "coverage_type"            # ✅ Added: "Coverage type (third-party, comprehensive)"
        ]
    },
    "warranty": {  # ✅ Changed from "warranty_document" to match original requirements
        "description": "Product warranty/guarantee document with validity period and terms & conditions.",
        "examples": [
            "PRODUCT WARRANTY, Product: Samsung Refrigerator, Serial No: SRF-789456123, Customer: Neha Kapoor, Warranty Period: 2 years, Valid Till: 14-06-2026",
            "Warranty Card: Apple iPhone, IMEI: 123456789012345, Purchase Date: 15-10-2024, Warranty: 1 year, Service Center: Apple Store, Bangalore"
        ],
        "fields": [
            "product_name",
            "serial_number",
            "model_number",            # ✅ Added: From original requirements
            "customer_name",           # ✅ Added: "Customer name & contact"
            "customer_contact",        # ✅ Added: "Customer name & contact"
            "purchase_date",
            "seller_name",             # ✅ Added: "Purchase date & seller details"
            "seller_address",          # ✅ Added: "Purchase date & seller details"
            "warranty_start_date",     # ✅ Added: "Warranty period (start & end dates)"
            "warranty_end_date",       # ✅ Added: "Warranty period (start & end dates)"
            "warranty_period",
            "terms_conditions",        # ✅ Added: "Warranty terms & conditions"
            "service_center_contact",  # ✅ Added: "Service centre contact info"
            "exclusion_conditions"     # ✅ Added: "Conditions that void warranty"
        ]
    },
    "unknown": {  # ✅ Added: Required for low confidence classifications
        "description": "Unknown or unsupported document type",
        "examples": [],
        "fields": []
    }
}