# Environment Setup & Deployment Guide — RetinaRAG

## 1. Prerequisites
- **Python:** `3.10`, `3.11`, or `3.12` (recommended `3.12`)
- **Git & Git LFS:** Required to pull the 3 trained `.pth` model checkpoints (`~147 MB` total).
- **OS Support:** Windows 10/11 (PowerShell), macOS, or Linux (Debian Bookworm Linux compatibility hotfix included in `app/app.py`).

---

## 2. Local Installation & Verification

```bash
# 1. Clone the repository with LFS weights
git clone https://github.com/Shariar-Ahamed/hybrid-retinal-dr-detection-xai.git
cd hybrid-retinal-dr-detection-xai
git lfs pull

# 2. Create and activate virtual environment
python -m venv venv
# Windows (PowerShell):
.\venv\Scripts\Activate.ps1
# Linux / macOS:
source venv/bin/activate

# 3. Install dependencies
pip install --upgrade pip
pip install -r requirements.txt
```

Verify that all 3 model checkpoints exist in `models/`:
- `models/best_dr_model_efficientnet_b0.pth` (~18.5 MB)
- `models/best_dr_model_densenet121.pth` (~30.0 MB)
- `models/best_dr_model_resnet50.pth` (~98.6 MB)

Run the automated test suite:
```bash
python -m unittest discover -s tests -v
```
Expected result: `Ran 11 tests ... OK`.

---

## 3. Running the Applications Locally

### Option A: Streamlit Clinical Workstation (Primary Customized UI)
```bash
streamlit run app/app.py
```
Access at `http://localhost:8501`.

### Option B: Gradio Workstation (Secondary Entrypoint)
*(Requires `gradio` installed if not already in environment: `pip install gradio`)*
```bash
python app.py
```
Access at `http://localhost:7860`.

---

## 4. Streamlit Community Cloud Deployment (Live Production)
The primary interactive workstation is deployed at:  
**https://hybrid-retinal-dr-detection-xai.streamlit.app/**

Cloud deployment settings on `share.streamlit.io`:
- **Repository:** `Shariar-Ahamed/hybrid-retinal-dr-detection-xai` (**Public**)
- **Branch:** `main`
- **Main file path:** `app/app.py`
- **System packages:** `packages.txt` (`libgl1`) + built-in Debian Bookworm `libglib-2.0`/`libgthread-2.0` preload hotfix in `app/app.py`.
- **Memory Optimization:** `@st.cache_resource(max_entries=1)` keeps at most 1 CNN backbone cached in free-tier RAM at a time.

---

## 5. Dataset Preparation & Model Retraining (Optional)
1. Download Kaggle **APTOS 2019 Blindness Detection** (`train.csv` + `train_images/`) into `data/aptos2019/`.
2. Generate stratified 80/10/10 splits:
   ```bash
   python src/preprocess.py --aptos-dir data/aptos2019
   ```
3. Train models via CLI (or Google Colab notebooks in `notebooks/`):
   ```bash
   python src/train.py --backbone efficientnet_b0 --epochs 20 --batch-size 16 --lr 0.0001
   ```
