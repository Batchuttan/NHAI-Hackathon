# Sample & Reference Data Directory

## Confidentiality Notice
The official NHAI Innovation Hackathon 8.0 sample DPR documents are provided strictly for hackathon development and evaluation and **must not** be redistributed, committed to public repositories, or included in public archives.

Official NHAI sample data link (authorized participants only):
`https://drive.google.com/drive/folders/1zXd0nnfboLNdb2g6JhrJgfYNMSkz-qnF?usp=drive_link`

## Using Authorized NHAI Sample Files Locally
1. Download the authorized sample files from the official NHAI Google Drive link.
2. Place them in `data/nhai_sample/` (this path is gitignored).
3. Upload them via the **New DPR Review** page in the web UI or using `scripts/load_folder.py`.

## Synthetic Demo Dataset (Non-NHAI)
Because official NHAI sample files are not bundled in this repository, the platform includes a **clearly labeled synthetic demo generator** (`scripts/generate_synthetic_dpr.py` and the "Load Synthetic Demo Project" action in the UI).

- All synthetic files are explicitly watermarked as `SYNTHETIC DEMO DATA — NOT OFFICIAL NHAI DOCUMENT`.
- Synthetic discrepancies are designed solely to demonstrate the extraction, cross-document comparison, evidence tracing, severity classification, and human review pipeline.
- **No synthetic finding is ever presented as a real NHAI observation.**
