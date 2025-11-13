# Simple Web Interface for Searching Products on Alibaba and Downloading All Images

A minimal web tool that allows you to search for products on **Alibaba**, preview results, and download **all product images** into organized folders.

---

## 🚀 Features

- **Product Search**  
  Enter a keyword (e.g., *“KAINA Front brake ratchet SHAANXI”*) and get real Alibaba results.

- **Product Preview**  
  Shows product titles and main images.

- **Download All Images**  
  Click a product → downloads all its images into  
  `downloaded_images/[your_search_query]/`.

- **Local HTML Mode (Bypass Blocking)**  
  Allows using a saved HTML page to avoid Alibaba restrictions.

---

## 📦 Installation

Install all required Python packages:

```bash
pip install -r requirements.txt
```

---

## ▶️ Run the App

Start the Flask server:

```bash
python app.py
```

Then open your browser:

```
http://localhost:5000
```

---

## 🧑‍💻 Usage Guide

### Option 1 — Automatic Search (may be blocked)

1. Enter your search keyword  
2. Press **Search**  
3. Browse results with product names and main images  
4. Click **Download All Images** on the product  
5. Images will be saved to:

```
downloaded_images/[your_search_query]/
```

---

### Option 2 — Browser Script (recommended, bypasses blocking)

Use this method if Alibaba shows CAPTCHA or blocks requests.

Run:

```bash
python fetch_with_browser.py "KAINA Front brake ratchet SHAANXI"
```

Steps:

1. A real browser opens automatically  
2. Solve CAPTCHA if it appears  
3. Press **Enter** in terminal  
4. The loaded HTML page is saved to:

```
pages/search_page.html
```

5. In the web interface → enable **Use local HTML file**  
6. Press **Search**

---

### Option 3 — Manual Page Saving

1. Open:
```
https://www.alibaba.com/products/[your_query].html
```

2. Solve CAPTCHA  
3. Save page as:
```
pages/search_page.html
```
4. Enable **Use local HTML file**  
5. Click **Search**

---

## 📁 Project Structure

```
Alibaba_images/
├── app.py                      # Flask web application
├── download_images.py          # Core image downloader
├── fetch_with_browser.py       # Browser-based HTML fetcher
├── requirements.txt            # Python dependencies
├── templates/
│   └── index.html              # Web interface
└── downloaded_images/          # Saved product images
    └── [search_query]/         # Folder for each query
```

---

## 📝 Notes

- All images are saved inside `downloaded_images/`  
- Each search term creates its own folder  
- Duplicate images are automatically skipped  
- Uses the same parsing logic as `download_images.py`
