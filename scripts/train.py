"""
Training script for LSTM and STGCN models.
Usage:
    python scripts/train.py --model LSTM --epochs 100 --batch_size 16
    python scripts/train.py --model STGCN --epochs 100 --batch_size 16
"""

import os
import sys
import time
import argparse

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import torch
import torch.nn as nn
from datetime import datetime
from src.data.data_loader import get_dataloaders
from src.models import get_model_class
from config import CHECKPOINT_ROOT, MODEL_NAME, MODEL_PARAMS, FEATURE_COLS, SEQ_OUT, LEARNING_RATE, EPOCHS, DEVICE, PEAK_LOSS_WEIGHT, BATCH_SIZE, SEQ_IN
import json

try:
    import mlflow
    MLFLOW_AVAILABLE = True
except Exception:
    MLFLOW_AVAILABLE = False


def _scaler_to_dict(scaler):
    return {"mean": scaler.mean_.tolist(), "scale": scaler.scale_.tolist(), "var": scaler.var_.tolist()}


def save_scalers_json(scaler_x, scalers_y, save_dir):
    sx = _scaler_to_dict(scaler_x)
    sy = [_scaler_to_dict(s) for s in scalers_y]
    with open(os.path.join(save_dir, "scaler_x.json"), "w") as f:
        json.dump(sx, f)
    with open(os.path.join(save_dir, "scalers_y.json"), "w") as f:
        json.dump(sy, f)


def train(model_name='LSTMTimeSeriesModel', epochs=EPOCHS, batch_size=BATCH_SIZE, lr=LEARNING_RATE, checkpoint_dir=CHECKPOINT_ROOT):
    global MLFLOW_AVAILABLE
    print(f"Starting training for {model_name}...")
    
    train_loader, val_loader, test_loader, scaler_x, scalers_y, _ = get_dataloaders()
    print("Using day-based split for train/val/test (prefer 11/1/1 days when available).")
    print(f"Data loaded: {len(train_loader)} train batches, {len(val_loader)} val batches")
    
    model_cls = get_model_class(model_name)
    model_args = {"in_features": len(FEATURE_COLS['A_N']), "out_steps": SEQ_OUT}
    model_args.update(MODEL_PARAMS.get(model_name, {}))
    model = model_cls(**model_args).to(DEVICE)
    print(f"Model created: {model_name}, in_features={model_args['in_features']}, out_steps={model_args['out_steps']}")
    
    criterion = nn.L1Loss(reduction='none')
    optimizer = torch.optim.Adam(model.parameters(), lr=lr)
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    save_dir = os.path.join(checkpoint_dir, model_name, timestamp)
    os.makedirs(save_dir, exist_ok=True)
    
    best_loss = float('inf')

    if MLFLOW_AVAILABLE:
        try:
            mlflow.start_run(run_name=f"{model_name}_{timestamp}")
            mlflow.log_param("model_name", model_name)
            mlflow.log_param("epochs", epochs)
            mlflow.log_param("batch_size", batch_size)
            mlflow.log_param("learning_rate", lr)
            mlflow.log_param("seq_in", SEQ_IN)
            mlflow.log_param("seq_out", SEQ_OUT)
            try:
                mlflow.log_param("model_params", str(MODEL_PARAMS.get(model_name, {})))
            except Exception:
                pass
        except Exception as e:
            print("MLflow start_run failed, continuing without MLflow:", e)
            MLFLOW_AVAILABLE = False

    try:
        for epoch in range(epochs):
            print(f"Epoch {epoch+1}/{epochs} starting...")
            model.train()
            total_loss = 0
            for i, (x, y) in enumerate(train_loader):
                try:
                    x, y = x.to(DEVICE), y.to(DEVICE)
                    pred = model(x)
                    if torch.isnan(pred).any():
                        print("NaN in pred")
                        continue
                    raw_loss = criterion(pred.squeeze(-1), y)
                    weights = 1.0 + PEAK_LOSS_WEIGHT * torch.relu(y)
                    loss = (raw_loss * weights).mean()
                    if torch.isnan(loss):
                        print("NaN in loss")
                        continue
                    optimizer.zero_grad()
                    loss.backward()
                    optimizer.step()
                    total_loss += loss.item()
                    if i % 20 == 0:
                        print(f"  Batch {i}: loss={loss.item():.4f}")
                except KeyboardInterrupt:
                    print(f"Training interrupted at batch {i}")
                    raise
                except Exception as e:
                    print(f"Error at batch {i}: {e}")
                    break
            print(f"Epoch {epoch+1} train loss: {total_loss / len(train_loader):.4f}")
            
            model.eval()
            val_loss = 0
            with torch.no_grad():
                for x, y in val_loader:
                    x, y = x.to(DEVICE), y.to(DEVICE)
                    pred = model(x)
                    val_loss += criterion(pred.squeeze(-1), y).mean().item()
            
            avg_train = total_loss / len(train_loader)
            avg_val = val_loss / len(val_loader)
            if epoch % 10 == 0 or epoch == epochs - 1:
                print(f"Epoch {epoch+1:3d} | Train Loss: {avg_train:.6f} | Val Loss: {avg_val:.6f}")

            if MLFLOW_AVAILABLE:
                try:
                    mlflow.log_metric('val_loss', avg_val, step=epoch)
                    mlflow.log_metric('train_loss', avg_train, step=epoch)
                except Exception:
                    pass
            
            if avg_val < best_loss:
                best_loss = avg_val
                torch.save(model.state_dict(), f"{save_dir}/best_model.pth")
                torch.save(scalers_y, f"{save_dir}/scalers_y.pth")
                torch.save(scaler_x, f"{save_dir}/scaler_x.pth")
                try:
                    save_scalers_json(scaler_x, scalers_y, save_dir)
                except Exception as e:
                    print("Failed to save scalers json:", e)

                if MLFLOW_AVAILABLE:
                    try:
                        mlflow.log_artifacts(save_dir)
                    except Exception as e:
                        print("mlflow log_artifacts failed:", e)
    finally:
        if MLFLOW_AVAILABLE:
            try:
                mlflow.end_run()
            except Exception:
                pass
    
    print(f"Training finished. Best model saved in {save_dir}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description='Train traffic prediction models')
    parser.add_argument('--model', type=str, default='LSTMTimeSeriesModel', choices=['LSTMTimeSeriesModel', 'STGCNModel'],
                        help='Model type to train')
    parser.add_argument('--epochs', type=int, default=EPOCHS, help='Number of epochs')
    parser.add_argument('--batch_size', type=int, default=BATCH_SIZE, help='Batch size')
    parser.add_argument('--lr', type=float, default=LEARNING_RATE, help='Learning rate')
    parser.add_argument('--checkpoint_dir', type=str, default=CHECKPOINT_ROOT, help='Checkpoint directory')
    
    args = parser.parse_args()
    train(args.model, args.epochs, args.batch_size, args.lr, args.checkpoint_dir)
