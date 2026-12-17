# ♻️ Smart Waste Scanner

Use your phone camera to scan an item and find out whether it is **recyclable** (paper, metal can, plastic, glass), **compostable** (organic/food waste) or **general waste**. Scans are logged and shown on a dashboard.

## How it works

1. Your phone opens the web page and uses its camera.
2. **MobileNet** (a pre-trained image model) runs *in the phone's browser* and guesses what the item is.
3. The guesses are sent to the Flask server (`/api/classify`), which maps them to a waste category and returns the bin + tip.
4. You tap **Log this item** (or fix a wrong guess) and it is saved in SQLite. The dashboard shows totals.

```
smart-waste/
├── app.py                  Flask server + API
├── requirements.txt
├── waste/
│   ├── classifier.py       label -> category rules (edit KEYWORDS to improve)
│   └── db.py               SQLite storage + stats
├── templates/
│   ├── index.html          phone scanner page
│   └── dashboard.html      stats + QR code
├── static/
│   ├── scanner.js          camera + AI + UI logic
│   └── style.css
├── tests/test_waste.py     pytest tests
├── data/                   SQLite database is created here
├── .devcontainer/devcontainer.json   GitHub Codespaces setup
└── .github/workflows/ci.yml          runs tests on every push
```

## Step by step (GitHub Codespaces + your phone)

### 1. Put the code on GitHub
1. Go to https://github.com/new, name it `smart-waste`, click **Create repository**.
2. Click **uploading an existing file**, drag in **everything inside** the `smart-waste` folder (keep the sub-folders, including the hidden `.devcontainer` and `.github` folders), and click **Commit changes**.
   - Hidden folders can be skipped by drag-and-drop on some systems. If so, use git instead:
   ```bash
   cd smart-waste
   git init && git add -A && git commit -m "Initial commit"
   git branch -M main
   git remote add origin https://github.com/<your-username>/smart-waste.git
   git push -u origin main
   ```

### 2. Open it in a Codespace
1. On the repo page click **Code → Codespaces → Create codespace on main**.
2. Wait about a minute. It installs Python and the requirements and **starts the server automatically**.
   If it did not start, open the terminal and run:
   ```bash
   python app.py
   ```

### 3. Make the port reachable from your phone
1. Open the **Ports** tab (bottom panel in the Codespace).
2. Find port **5000**, right-click it → **Port Visibility → Public**.
   (Or in the terminal: `gh codespace ports visibility 5000:public -c $CODESPACE_NAME`)
3. Copy the **Forwarded Address**. It looks like `https://<name>-5000.app.github.dev`.

> Keep it **Private** if you prefer: it still works on your phone as long as the phone browser is signed in to the same GitHub account.

### 4. Connect your phone as the scanner
1. On the computer, open `<forwarded address>/dashboard`. A **QR code** is at the bottom.
2. Scan it with your phone camera and open the link.
3. Tap **Start camera** and **Allow** camera access. (Camera access works because Codespaces uses `https://`.)
4. Point at one item, tap **Scan item** (or turn on **Auto-scan**).
5. You get: Recyclable / Compostable / Non-recyclable, which bin, and a tip. Tap **Log this item** to save it.
6. If the guess is wrong, open **Wrong? Choose the correct type** and tap the right one.

No camera or poor light? Use **Use photo** (takes/chooses a picture) or type the item name (e.g. `banana peel`).

### 5. Run the tests
```bash
pytest -q
```
Tests also run automatically on GitHub under the **Actions** tab.

## Run it locally instead (no Codespaces)
```bash
pip install -r requirements.txt
python app.py
```
Your phone can only use the camera over HTTPS, so for a local run either use a tunnel (`ngrok http 5000` or `cloudflared tunnel --url http://localhost:5000`) or just use Codespaces.

## API

| Method | Path | Purpose |
|---|---|---|
| POST | `/api/classify` | `{"predictions":[{"className","probability"}]}` → category |
| GET | `/api/lookup?q=banana` | classify typed text |
| POST | `/api/scans` | log a scan `{"category","label","confidence","source","corrected"}` |
| GET | `/api/scans?limit=20` | recent scans |
| GET | `/api/stats` | totals and diversion rate |
| POST | `/api/reset` | delete all scans |

## Accuracy: please read

MobileNet is trained on 1,000 general object classes, **not on waste**. It handles fruit/vegetables, envelopes, cartons and bottles reasonably well, but it has no "aluminium can" class, so cans are often guessed as "milk can" or "pop bottle" and can be mislabelled. The app shows its confidence, says "Not sure" when low, and lets you correct it.

To make it much more accurate:
1. Go to https://teachablemachine.withgoogle.com → **Image Project**.
2. Create classes `paper`, `can`, `plastic`, `glass`, `organic`, `general` and upload 50–100 photos of each from your own bins.
3. Train and export the model, then swap it into `static/scanner.js` in place of `mobilenet.load()` (use the `@teachablemachine/image` library, and send its class names with probabilities to `/api/classify`; the class names `paper`, `can`, etc. already match the classifier's keywords).

Always follow your local council's recycling rules, which vary by area.

## Ideas to extend
- Barcode scanning for packaged items
- User accounts, or a bin-level sensor integration
- Export scans to CSV
