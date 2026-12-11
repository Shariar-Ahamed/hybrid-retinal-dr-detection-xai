# Technology Stack — RetinaRAG Clinical Workstation

## 1. Core Runtime & Languages

| Component | Technology | Role in Repository |
| :--- | :--- | :--- |
| **Language** | Python 3.12 (compatible with 3.10 / 3.11) | End-to-end ML training, preprocessing, RAG, Knowledge Graph, and UI orchestration. |
| **Deep Learning** | PyTorch (`torch`) & `torchvision` | Backbone loading (`EfficientNet-B0`, `DenseNet121`, `ResNet50`), CBAM layers, and inference/training. |
| **Computer Vision** | `opencv-python-headless` & `Pillow (PIL)` | OOD quality gates (Laplacian blur, RGB stats), border cropping, Ben Graham Gaussian subtraction, CLAHE. |

---

## 2. Vector Indexing, Retrieval & Generative AI

| Component | Technology | Role in Repository |
| :--- | :--- | :--- |
| **Visual Vector DB** | `faiss-cpu` (`IndexFlatIP`) + `numpy` fallback | Exact inner-product / cosine similarity retrieval over L2-normalized 256-D embeddings (`RetinalVisualVectorDB`). |
| **Guideline Vector DB** | `scikit-learn` (`TfidfVectorizer`, 1–2 n-gram) + `faiss` / `numpy` | Dense-lexical similarity search with ICDR grade boosting (`ClinicalGuidelineRAGEngine`). |
| **Clinical RAG Synthesis** | Local Deterministic Engine + Google **Gemini 2.5 Flash** REST API | Citation-grounded offline clinical summaries by default; optional REST call to `gemini-2.5-flash` when API key provided. |
| **Explainability Charts** | `matplotlib` (`Agg` headless backend) & inline `SVG` | Renders high-DPI (`220 DPI`) RAG evidence bar charts (`render_rag_visual_evidence_card`) and directed Knowledge Graph SVGs. |

---

## 3. User Interfaces & Reporting

| Component | Technology | Role in Repository |
| :--- | :--- | :--- |
| **Primary Custom UI** | Streamlit (`app/app.py`, `app/style.css`, `.streamlit/config.toml`) | Dark-graphite clinical workstation (`DM Sans` font), camera/file uploader, interactive sliders, session triage log, and tabs. |
| **Secondary UI Entrypoint** | Gradio `6.32.0` (`app.py`, `app_gradio.py`) | ZeroGPU-compatible (`spaces.GPU`) clinical screening UI retained in root. |
| **PDF Generation** | `reportlab` (`SimpleDocTemplate`, `InMemoryImage`) | Compiles Zero-PHI clinical DR triage certificates purely in RAM (`BytesIO`). |

---

## 4. Training, Evaluation & Cloud Tooling

| Component | Technology | Role in Repository |
| :--- | :--- | :--- |
| **Training & Metrics** | `pandas`, `scikit-learn` (`cohen_kappa_score`, `f1_score`, `train_test_split`), `seaborn` | Stratified 80/10/10 dataset splitting, inverse class-weighted `CrossEntropyLoss`, QWK tracking, Jupyter notebooks (`notebooks/`). |
| **Testing** | Python `unittest` (`tests/test_framework.py`) | 11 automated unit & integration checks across all core modules. |
| **Artifact Storage** | Git LFS (`.gitattributes`: `*.pth`) | Tracks the 3 trained checkpoint weights (~18.5 MB, ~30.0 MB, ~98.6 MB). |
| **Hosting & Target Decoupling** | Streamlit Cloud / Hugging Face Spaces / Planned Vercel Frontend | Live Streamlit Cloud app (`app/app.py`); Linux system dependency `libgl1` via `packages.txt`; planned Vercel Next.js UI + HF FastAPI split (`temp/vercel-deploy.md`). |
