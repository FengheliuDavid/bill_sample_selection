# Data Transfer Guide: Windows → HPC Cluster

For transferring large numbers of PDFs from a local Windows machine (e.g. Dropbox) to the HPC cluster.

---

## Prerequisites

- **7-Zip** installed on Windows — download free from [7-zip.org](https://7-zip.org)
- SSH access to the cluster via **MobaXterm** (`fl488@hpc.som.yale.edu`)

---

## Step 1 — Create a zip file on Windows

Open **Command Prompt** (`Win+R` → type `cmd` → Enter) and run:

```cmd
"C:\Program Files\7-Zip\7z.exe" a -mx=0 D:\complaints_pdfs.zip "D:\Dropbox\ComplaintText\Data"
```

**Notes:**
- `-mx=0` skips compression (store only) — PDFs don't compress, so this is much faster
- Adjust the source path if your Dropbox folder is in a different location
- For thousands of files this may take a few minutes

---

## Step 2 — Transfer using MobaXterm's built-in SFTP panel

This is the most reliable method for large files — avoids SSH timeout issues that cause `scp` to drop mid-transfer.

1. Open a normal **SSH session** to the cluster in MobaXterm (`fl488@hpc.som.yale.edu`)
2. In the **left sidebar**, navigate to `/gpfs/home/fl488/process_OSHA_complaints/`
3. Click the **upload button** (arrow pointing up) at the top of the sidebar
4. Browse to `D:\complaints_pdfs.zip` and select it
5. Wait for the upload to complete — a progress bar will appear

**Do NOT use `scp D:/...` from a local terminal** — bash interprets `D:` as a hostname and the transfer fails. Even with `-o ServerAliveInterval=30`, long-running scp sessions can be dropped by VPN or firewall timeouts. The SFTP panel handles both issues reliably.

---

## Step 3 — On the cluster, check internal structure

Before unzipping, verify what folder structure is inside the zip:

```bash
unzip -l /gpfs/home/fl488/process_OSHA_complaints/complaints_pdfs.zip | head -10
```

The zip from `D:\Dropbox\ComplaintText\Data` contains a top-level `Data/` folder with state subfolders inside (e.g. `Data/Iowa/`, `Data/Michigan/`).

---

## Step 4 — Unzip and promote state folders

```bash
cd /gpfs/home/fl488/process_OSHA_complaints
mkdir -p PDFs
unzip complaints_pdfs.zip -d PDFs/
mv PDFs/Data/* PDFs/
rmdir PDFs/Data
```

**If `mv` fails with "Permission denied"** (can happen with Windows-originated zip files on certain folders like South Carolina), fix with:

```bash
chmod -R 755 "PDFs/Data/<FolderName>"
cp -r "PDFs/Data/<FolderName>/." "PDFs/<FolderName>/"
rm -rf "PDFs/Data/<FolderName>"
rmdir PDFs/Data
```

---

## Step 5 — Fix any folder name typos

Check folder names and rename if needed. Known issue: `Ilinois` (missing one `l`):

```bash
mv "/gpfs/home/fl488/process_OSHA_complaints/PDFs/Ilinois" \
   "/gpfs/home/fl488/process_OSHA_complaints/PDFs/Illinois"
```

---

## Step 6 — Clean up the zip

```bash
rm /gpfs/home/fl488/process_OSHA_complaints/complaints_pdfs.zip
```

---

## Step 7 — Verify final structure

```bash
ls /gpfs/home/fl488/process_OSHA_complaints/PDFs/
```

Expected: one subfolder per state, each containing PDFs (and possibly some `.xlsx` admin files which the pipeline ignores).

---

## Destination on cluster

All PDFs are organized at:

```
/gpfs/home/fl488/process_OSHA_complaints/PDFs/<State>/<files>
```

This folder feeds into the PDF-to-image conversion pipeline at:

```
/gpfs/home/fl488/process_OSHA_complaints/VLM_extraction/PDF-to-image/pdf_to_images.py
```
