# Harrylife Bricks Manager

A LEGO collection tracker in the style of Harrylife TCG Manager. It includes every LEGO set, minifig and part ever released, with every colour each part comes in. Every day a GitHub Action downloads the latest data from Rebrickable's free LEGO database and republishes the site.

## Features
- **Sets**: every theme as a coloured button, with a completion % for each theme. Inside a theme you get sub-theme chips, a search box, sorting (year, set number, name, pieces, owned first) and Owned/Missing filters.
- **Set page**: image, details, a parts checklist with a "% collected" bar, the minifigs inside, and links to BrickLink, BrickEconomy, Rebrickable and LEGO.com.
- **Minifigs**: every minifig, with search and sorting, the sets it appears in, and its parts.
- **Parts**: every part, browsable by category or by colour, plus a picture of the part in every colour it was made in.
- **Portfolios**: as many as you want. Add sets, minifigs and parts (in a colour) with quantity, value, condition and a note. Shows the total value of each portfolio and the whole collection.
- **Settings**: dark/light theme, currency (CAD by default), grid/list layout, copy/restore a backup, a Changelogs page, and an optional account (Google or email) that syncs across devices.

> Prices: LEGO has no free public price feed like TCGplayer, so you type in a value for each item. Every item page links to BrickLink and BrickEconomy so you can check current prices.

---

## Setup (works from your phone)

### 1. Create the repository
1. Go to **github.com** and sign in.
2. Tap **+** → **New repository**.
3. Name it `harrylife-bricks-manager`, set it to **Public**, and tap **Create repository**.

### 2. Upload the files
1. In the new repo, tap **Add file** → **Upload files**.
2. Select these 6 files from the unzipped folder: `index.html`, `build_data.py`, `firebase-config.js`, `manifest.json`, `icon.svg`, `README.md`.
3. Tap **Commit changes**.

### 3. Turn on GitHub Pages
1. Open the repo's **Settings** → **Pages**.
2. Under **Build and deployment → Source**, choose **GitHub Actions**.

### 4. Add the workflow (this builds the LEGO database)
1. Open the **Actions** tab → **set up a workflow yourself**.
2. Delete everything in the editor and paste in the whole contents of `deploy.yml`. It's in the zip under `.github/workflows/`, and also copied at the bottom of this guide.
3. Tap **Commit changes**.

### 5. Wait for it, then open your site
- In **Actions** you'll see "Build LEGO database and deploy site" running. It takes about 3–6 minutes.
- When it shows a green tick, your site is at:
  **`https://YOUR-USERNAME.github.io/harrylife-bricks-manager/`**
- On your phone, open the site in Chrome → **⋮** → **Add to Home screen** to install it like an app.
- It refreshes automatically every day. To refresh now: **Actions** → the workflow → **Run workflow**.

### 6. (Optional) Accounts and sync across devices
Until you do this, your collection is saved on each device, and **Settings → Copy backup** lets you move it between devices.
1. Go to **console.firebase.google.com** → **Create a project** (Analytics can be turned off).
2. **Build → Authentication → Get started**. Turn on **Google** and **Email/Password**.
3. In **Authentication → Settings → Authorized domains**, add `YOUR-USERNAME.github.io`.
4. **Build → Firestore Database → Create database** (production mode). Open **Rules**, replace them with this, and tap **Publish**:
   ```
   rules_version = '2';
   service cloud.firestore {
     match /databases/{database}/documents {
       match /users/{uid} {
         allow read, write: if request.auth != null && request.auth.uid == uid;
       }
     }
   }
   ```
5. **Project settings (⚙) → Your apps → Web (</>)** → register the app and copy the `firebaseConfig` values.
6. In GitHub, open `firebase-config.js` → ✏️ edit, and replace `null` with your config:
   ```js
   window.FIREBASE_CONFIG = { apiKey: "…", authDomain: "…", projectId: "…", appId: "…" };
   ```
   Commit. The site redeploys on its own, and **Sign in / Create account** appears in Settings and the welcome popup.

---

## deploy.yml (copy for step 4)
```yaml
name: Build LEGO database and deploy site

on:
  push:
    branches: [main]
  workflow_dispatch:
  schedule:
    - cron: "17 9 * * *"   # refresh the catalogue every day

permissions:
  contents: read
  pages: write
  id-token: write

concurrency:
  group: pages
  cancel-in-progress: true

jobs:
  build-and-deploy:
    runs-on: ubuntu-latest
    environment:
      name: github-pages
      url: ${{ steps.deployment.outputs.page_url }}
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - name: Download every set, minifig and part from Rebrickable
        run: |
          mkdir -p _site
          python build_data.py --out _site/data
      - name: Copy website files
        run: |
          cp index.html _site/
          cp firebase-config.js _site/ || true
          cp manifest.json _site/ || true
          cp icon.svg _site/ || true
          touch _site/.nojekyll
      - uses: actions/configure-pages@v5
      - uses: actions/upload-pages-artifact@v3
        with:
          path: _site
      - id: deployment
        uses: actions/deploy-pages@v4
```

Data © Rebrickable (free LEGO database). LEGO® is a trademark of the LEGO Group, which does not sponsor or endorse this site.
