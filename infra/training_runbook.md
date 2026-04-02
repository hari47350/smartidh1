# Training Runbook

## Project: ML Training Infrastructure Setup

### Objective

Provision a reproducible training environment where the team can:

* Run a toy training job
* Log experiment metadata
* Save model checkpoints
* Visualise experiments via MLflow UI

This setup validates the end-to-end ML training pipeline before production workloads.

---

## System Requirements

* Windows 10/11
* Python 3.10+
* PowerShell
* Virtual environment (recommended)
* Internet (for package installation)

---

## Directory Structure

```text
smartidh3/
├── infra/
│   └── training_runbook.md
├── experiments/
│   ├── checkpoints/
│   └── logs/
├── src/
│   └── train.py
├── mlflow.db
├── requirements.txt
└── README.md
```

---

## Environment Setup

### 1. Activate Virtual Environment

```powershell
.venv\Scripts\Activate.ps1
```

### 2. Install Dependencies

```powershell
pip install -r requirements.txt
```

Ensure the following are installed:

* torch
* mlflow

---

## Start MLflow Server

Run in a dedicated terminal and KEEP IT OPEN:

```powershell
mlflow server --backend-store-uri sqlite:///mlflow.db --default-artifact-root ./artifacts --host 127.0.0.1 --port 5000
```

Expected output:

```
Uvicorn running on http://127.0.0.1:5000
```

Access MLflow UI in browser:
[http://127.0.0.1:5000](http://127.0.0.1:5000)

---

## Training Script Configuration

File: `src/train.py`

```python
import os
import warnings
warnings.filterwarnings("ignore", category=FutureWarning)
os.environ["MLFLOW_DISABLE_RUN_LOG_EMOJI"] = "true"

import mlflow
import torch
import torch.nn as nn
import torch.optim as optim

mlflow.set_tracking_uri("http://127.0.0.1:5000")
mlflow.set_experiment("toy-training")

with mlflow.start_run():
    mlflow.log_param("lr", 0.001)
    mlflow.log_param("epochs", 5)

    model = nn.Linear(784, 10)
    optimizer = optim.Adam(model.parameters(), lr=0.001)

    for epoch in range(5):
        loss = torch.rand(1).item()  # Simulated loss
        print(f"Epoch {epoch}: Loss {loss}")
        mlflow.log_metric("loss", loss, step=epoch)

    os.makedirs("experiments/checkpoints", exist_ok=True)
    torch.save(model.state_dict(), "experiments/checkpoints/model.pt")

    mlflow.log_artifact("experiments/checkpoints/model.pt")
```

---

## Running Training

In another terminal:

```powershell
set PYTHONIOENCODING=utf-8
python src/train.py
```

Expected output: Epoch-wise loss values with no errors.

---

## Validation Checklist

✅ Model training runs successfully
✅ Checkpoint stored in `experiments/checkpoints/model.pt`
✅ MLflow logs parameters and metrics
✅ MLflow UI shows experiment `toy-training`
✅ Artifacts visible in dashboard

---

## Troubleshooting

| Issue                 | Fix                              |
| --------------------- | -------------------------------- |
| Windows Unicode crash | Set `PYTHONIOENCODING=utf-8`     |
| Missing metadata      | Delete corrupted `mlruns` folder |
| No UI                 | Ensure MLflow server is running  |

---

## Conclusion

This setup confirms the end-to-end functionality of the ML training pipeline. The infrastructure is now ready for scalable training and experiment tracking.

---

### Prepared By

ML Infrastructure Setup
Date: 25-Nov-2025
