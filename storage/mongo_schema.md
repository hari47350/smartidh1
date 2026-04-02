# MongoDB Schema: doc_management

## Database: doc_management

### Collection: users

- _id: ObjectId        ← this IS the tenant
- name: String
- email: String (unique)
- role: String
- is_verified: Boolean
- created_at: Date
- updated_at: Date

**Indexes**
- `{ email: 1 } `→ unique

---

### Collection: documents
- _id: ObjectId
- title: String
- content: String
- tags: [String]
- created_by: ObjectId
- document_type :  [String]   
- raw_document_id : ObjectId  
- expiry_date : null
- created_at: Date
- updated_at: Date

**Indexes**
- `{ created_by: 1, title: 1 }`
- `{ created_by: 1, tags: 1 }`
- `{ created_at: -1 }`

---

### Collection: audit_logs
- _id: ObjectId
- user_id: ObjectId
- action: String
- document_id: ObjectId
- timestamp: Date

**Indexes**

- `{ user_id: 1, timestamp: -1 }` → for user activity lookups

---

### Collection: raw_documents
- _id: ObjectId
- original_filename: String
- file_type: String
- s3_key: String
- file_url: String
- sha256: String
- uploaded_by: ObjectId   ← user_id
- created_at: Date


**Indexes**
- `{ uploaded_by: 1, sha256: 1 }` → unique
- `{ uploaded_by: 1, created_at: -1 }`


---

### Collection: parsed_segments
- _id: ObjectId
- raw_document_id: ObjectId (ref: raw_documents)
- segment_text: String
- metadata: Object (page, section, etc.)
- created_at: Date
- updated_at: Date

**Indexes**
- `{ raw_document_id: 1 }` → fast lookup of segments by source doc
- `{ segment_text: "text" }` → full-text search index on segment content

### collection : health_reports
{
  "_id": ObjectId,
  "document_id": ObjectId,
  "patient_name": String,
  "doctor_name": String,
  "hospital_name": String,
  "report_date": Date,
  "diagnosis": [String],
  "created_at": Date
}


**Indexes**
db.health_records.create_index([("user_id", 1), ("created_at", -1)])
db.health_records.create_index([("user_id", 1), ("due_date", 1)])

### collection : health_snapshots
{
  "_id": ObjectId,
  "user_id": ObjectId,
  "generated_at": ISODate,
  "summary": {
    "total_health_documents": 5,
    "documents_by_type": {
      "hospital_bill": 2,
      "lab_report": 2,
      "prescription": 1
    },
    "latest_document_date": "2026-01-20T18:46:30Z"
  }
}
### collection : prescriptions
{
  "_id": ObjectId,
  "document_id": ObjectId,
  "user_id": ObjectId,
  "raw_text": String,
  "created_at": Date
}

### collection :medical_bills
{
  "_id": ObjectId,
  "document_id": ObjectId,
  "user_id": ObjectId,
  "raw_text": String,
  "created_at": Date
}
### collection :receipts
{
  "_id": ObjectId,
  "document_id": ObjectId,
  "user_id": ObjectId,
  "raw_text": String,
  "created_at": Date
}
### collection :id_cards
{
  "_id": ObjectId,
  "document_id": ObjectId,
  "user_id": ObjectId,
  "raw_text": String,
  "created_at": Date
}
### collection :passports
{
  "_id": ObjectId,
  "document_id": ObjectId,
  "user_id": ObjectId,
  "raw_text": String,
  "created_at": Date
}
### collection :insurance_documents
{
  "_id": ObjectId,
  "document_id": ObjectId,
  "user_id": ObjectId,
  "raw_text": String,
  "created_at": Date
}
### collection :warranty_documents
{
  "_id": ObjectId,
  "document_id": ObjectId,
  "user_id": ObjectId,
  "raw_text": String,
  "created_at": Date
}
### collection :tax_documents
{
  "_id": ObjectId,
  "document_id": ObjectId,
  "user_id": ObjectId,
  "raw_text": String,
  "created_at": Date
}