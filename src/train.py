import os
os.environ["MLFLOW_DISABLE_RUN_LOG_EMOJI"] = "true"

import mlflow
import torch
import torch.nn as nn
import torch.optim as optim

# Force MLflow to use local file storage cleanly
mlflow.set_tracking_uri("file:./mlruns")
mlflow.set_experiment("toy-training")

with mlflow.start_run():
    mlflow.log_param("lr", 0.001)
    mlflow.log_param("epochs", 5)

    model = nn.Linear(784, 10)
    optimizer = optim.Adam(model.parameters(), lr=0.001)

    for epoch in range(5):
        loss = torch.rand(1).item()
        print(f"Epoch {epoch}: Loss {loss}")
        mlflow.log_metric("loss", loss, step=epoch)

    # Save model
    os.makedirs("experiments/checkpoints", exist_ok=True)
    torch.save(model.state_dict(), "experiments/checkpoints/model.pt")

    # Log artifact safely
    mlflow.log_artifact("experiments/checkpoints/model.pt")
