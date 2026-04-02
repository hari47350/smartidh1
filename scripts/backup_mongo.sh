#!/bin/bash
TIMESTAMP=$(date +"%Y%m%d_%H%M%S")
mongodump --uri="mongodb://localhost:27017/mydb" --out="/backups/mongo_$TIMESTAMP"
