import os
import re
import json
import time
import asyncio
import requests
from flask import Flask, render_template, request, jsonify
from bs4 import BeautifulSoup
from urllib.parse import quote_plus, urljoin
from playwright.sync_api import sync_playwright
from PIL import Image
from io import BytesIO

app = Flask(__name__)

# Global Playwright instance to keep browser open
playwright_instance = None
browser_instance = None

# Headers to mimic a browser request
HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7',
    'Accept-Language': 'en-US,en;q=0.9,ru;q=0.8',
    'Accept-Encoding': 'gzip, deflate, br',
    'Connection': 'keep-alive',
    'Upgrade-Insecure-Requests': '1',
    'Sec-Fetch-Dest': 'document',
    'Sec-Fetch-Mode': 'navigate',
    'Sec-Fetch-Site': 'none',
    'Sec-Fetch-User': '?1',
    'Cache-Control': 'max-age=0',
}


@app.route('/')
def index():
    """Main search page"""
    return render_template('index.html')


@app.route('/products')
def products_page():
    """Products management page"""
    return render_template('products.html')


@app.route('/api/products', methods=['GET'])
def get_products():
    """Get list of products from Marcaca_base.json"""
    try:
        json_path = os.path.join('data', 'Marcaca_base.json')
        if not os.path.exists(json_path):
            return jsonify({'error': 'Products database not found'}), 404
        
        with open(json_path, 'r', encoding='utf-8') as f:
            products = json.load(f)
        
        return jsonify({
            'success': True,
            'products': products,
            'total': len(products)
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/product-images', methods=['POST'])
def get_product_images():
    """Get all images from a Made-in-China product page without downloading"""
    product_url = request.json.get('product_url', '')
    
    if not product_url:
        return jsonify({'error': 'Product URL is required'}), 400
    
    try:
        # Fetch the page
        response = requests.get(product_url, headers=HEADERS, timeout=15)
        response.raise_for_status()
        html_content = response.text
        
        # Parse HTML
        soup = BeautifulSoup(html_content, 'html.parser')
        
        # Made-in-China stores product images in img.J-picImg-zoom-in tags
        image_urls = []
        
        # Find all product images with class J-picImg-zoom-in
        main_images = soup.find_all('img', class_='J-picImg-zoom-in')
        
        for img in main_images:
            src = img.get('src', '')
            if src:
                # Make URL absolute
                if src.startswith('//'):
                    src = 'https:' + src
                elif src.startswith('/'):
                    src = 'https://www.made-in-china.com' + src
                
                # Only add valid image URLs
                if src.startswith('http') and 'image.made-in-china.com' in src:
                    image_urls.append(src)
        
        return jsonify({
            'success': True,
            'images': image_urls,
            'total': len(image_urls)
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/close-browser', methods=['POST'])
def close_browser():
    """Close the persistent browser instance"""
    global playwright_instance, browser_instance
    
    try:
        if browser_instance:
            browser_instance.close()
            browser_instance = None
        
        if playwright_instance:
            playwright_instance.stop()
            playwright_instance = None
        
        return jsonify({
            'success': True,
            'message': 'Browser closed'
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/download-selected', methods=['POST'])
def download_selected_images():
    """Download only selected images"""
    image_urls = request.json.get('image_urls', [])
    product_name = request.json.get('product_name', 'product')
    
    if not image_urls:
        return jsonify({'error': 'No images selected'}), 400
    
    # Create output folder with product name
    folder_name = re.sub(r'[<>:"/\\|?*]', '_', product_name)
    output_folder = os.path.join('downloaded_images', folder_name)
    
    if not os.path.exists(output_folder):
        os.makedirs(output_folder)
    
    try:
        downloaded_count = 0
        failed_count = 0
        skipped_count = 0
        
        print(f"Downloading {len(image_urls)} selected images to {output_folder}")
        
        for idx, url in enumerate(image_urls, 1):
            try:
                # Extract unique ID from URL path
                # URL format: //image.made-in-china.com/202f0j00AeRqvnYtEVzF/Product-Name.webp
                url_parts = url.split('/')
                if len(url_parts) >= 2:
                    # Get unique ID (second to last part)
                    unique_id = url_parts[-2] if len(url_parts) > 1 else str(idx)
                    # Get original filename
                    original_filename = url_parts[-1].split('?')[0]
                    # Get extension
                    ext = original_filename.split('.')[-1] if '.' in original_filename else 'jpg'
                    
                    # Always save as JPG (convert webp to jpg)
                    filename = f"{unique_id}.jpg"
                else:
                    filename = f"image_{idx}.jpg"
                
                filepath = os.path.join(output_folder, filename)
                
                # Skip if already downloaded
                if os.path.exists(filepath):
                    print(f"Skipping {filename} - already exists")
                    downloaded_count += 1
                    skipped_count += 1
                    continue
                
                print(f"Downloading {idx}/{len(image_urls)}: {filename}")
                
                # Download image
                img_response = requests.get(url, headers=HEADERS, timeout=10)
                img_response.raise_for_status()
                
                # Convert webp to jpg if needed
                try:
                    # Open image with Pillow
                    img = Image.open(BytesIO(img_response.content))
                    
                    # Convert to RGB if needed (webp can have alpha channel)
                    if img.mode in ('RGBA', 'LA', 'P'):
                        # Create white background
                        background = Image.new('RGB', img.size, (255, 255, 255))
                        if img.mode == 'P':
                            img = img.convert('RGBA')
                        background.paste(img, mask=img.split()[-1] if img.mode in ('RGBA', 'LA') else None)
                        img = background
                    elif img.mode != 'RGB':
                        img = img.convert('RGB')
                    
                    # Save as JPG
                    img.save(filepath, 'JPEG', quality=95, optimize=True)
                    print(f"✓ Downloaded and converted to JPG: {filename}")
                except Exception as convert_error:
                    # If conversion fails, save original
                    print(f"Warning: Could not convert image, saving original: {convert_error}")
                    with open(filepath, 'wb') as f:
                        f.write(img_response.content)
                    print(f"✓ Downloaded (original format): {filename}")
                
                downloaded_count += 1
                
            except Exception as e:
                failed_count += 1
                print(f"✗ Failed to download {url}: {e}")
        
        print(f"Download complete: {downloaded_count} downloaded ({skipped_count} skipped), {failed_count} failed")
        
        return jsonify({
            'success': True,
            'downloaded': downloaded_count,
            'skipped': skipped_count,
            'failed': failed_count,
            'folder': output_folder
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


def fetch_with_browser(search_queries, save_path='pages/search_page.html', google_search_text=''):
    """Fetch page using Playwright with visible browser - opens multiple tabs for different searches
    
    Args:
        search_queries: dict with keys like 'sku', 'english', 'russian' and their search values
        google_search_text: text to search on Google Images
    """
    global playwright_instance, browser_instance
    
    print(f"Opening browser with multiple search tabs: {search_queries}")
    
    try:
        # Check if playwright/browser need to be reset due to thread issues
        needs_reset = False
        
        if playwright_instance is not None:
            try:
                # Try to check browser connection
                if browser_instance is not None:
                    browser_instance.is_connected()
            except Exception as e:
                print(f"Playwright/Browser in bad state: {e}")
                needs_reset = True
        
        # Reset playwright if needed
        if needs_reset or playwright_instance is None:
            # Clean up old instances
            if browser_instance is not None:
                try:
                    browser_instance.close()
                except:
                    pass
                browser_instance = None
            
            if playwright_instance is not None:
                try:
                    playwright_instance.stop()
                except:
                    pass
                playwright_instance = None
            
            # Create fresh instances
            print("Starting fresh Playwright instance...")
            playwright_instance = sync_playwright().start()
            browser_instance = None
        
        # Launch browser if not already open
        if browser_instance is None:
            print("Launching new browser instance...")
            browser_instance = playwright_instance.chromium.launch(
                headless=False,  # Видимый браузер
                args=[
                    '--disable-blink-features=AutomationControlled',
                    '--disable-dev-shm-usage',
                    '--no-sandbox'
                ]
            )
        
        # Create context with realistic settings
        context = browser_instance.new_context(
            viewport={'width': 1920, 'height': 1080},
            user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            locale='en-US',
            timezone_id='America/New_York'
        )
        
        # Remove automation indicators
        context.add_init_script("""
            Object.defineProperty(navigator, 'webdriver', {
                get: () => undefined
            });
        """)
        
        # Open tab with Google Images if search text provided
        if google_search_text:
            google_page = context.new_page()
            google_search_str = str(google_search_text)
            google_images_url = f"https://www.google.com/search?q={quote_plus(google_search_str)}&tbm=isch"
            print(f"Tab 1: Opening Google Images: {google_search_str}")
            try:
                google_page.goto(google_images_url, wait_until='domcontentloaded', timeout=30000)
            except Exception as e:
                print(f"Warning: Could not load Google Images: {e}")
        
        # Open Made-in-China tabs for each search query
        made_in_china_pages = []
        
        for search_type, search_value in search_queries.items():
            if not search_value:
                continue
                
            search_str = str(search_value)
            encoded_search = quote_plus(search_str)
            mic_url = f"https://www.made-in-china.com/productdirectory.do?subaction=hunt&style=b&mode=and&code=0&comProvince=nolimit&order=0&isOpenCorrection=1&org=top&keyword=&file=&searchType=0&word={encoded_search}"
            
            mic_page = context.new_page()
            print(f"Tab {len(made_in_china_pages) + 2}: Opening Made-in-China ({search_type}): {search_str}")
            
            try:
                mic_page.goto(mic_url, wait_until='domcontentloaded', timeout=60000)
                
                # Wait for products to load
                print(f"  Waiting for products to load on {search_type} tab...")
                try:
                    mic_page.wait_for_selector('div.list-node', timeout=20000)
                except:
                    mic_page.wait_for_selector('div.prod-list', timeout=10000)
                
                # Scroll to load lazy images on ALL tabs
                print(f"  Scrolling to load images on {search_type} tab...")
                for i in range(5):
                    mic_page.evaluate('window.scrollBy(0, window.innerHeight)')
                    time.sleep(0.8)
                
                made_in_china_pages.append({
                    'page': mic_page,
                    'type': search_type,
                    'query': search_str
                })
                print(f"  ✓ Tab {search_type} loaded successfully")
            except Exception as e:
                print(f"  ✗ Warning: Could not load Made-in-China tab ({search_type}): {e}")
        
        if not made_in_china_pages:
            raise Exception("No Made-in-China pages loaded successfully")
        
        # Collect HTML from all tabs and combine products
        print(f"\nCollecting products from {len(made_in_china_pages)} tabs...")
        all_html_contents = []
        
        for page_info in made_in_china_pages:
            try:
                html = page_info['page'].content()
                all_html_contents.append({
                    'html': html,
                    'type': page_info['type'],
                    'query': page_info['query']
                })
                print(f"  ✓ Collected HTML from {page_info['type']} tab")
            except Exception as e:
                print(f"  ✗ Failed to get HTML from {page_info['type']} tab: {e}")
        
        # Save first tab's HTML to file for debugging
        if all_html_contents:
            html_content = all_html_contents[0]['html']
            with open(save_path, 'w', encoding='utf-8') as f:
                f.write(html_content)
            print(f"✓ Primary page saved to: {save_path}")
        
        print("⚠️  Browser left open for manual inspection")
        print("   Close the browser window manually when done")
        
        # Return all HTML contents to be parsed
        return all_html_contents
        
    except Exception as e:
        # On error, clean up
        print(f"ERROR in fetch_with_browser: {e}")
        import traceback
        traceback.print_exc()
        
        if browser_instance:
            try:
                browser_instance.close()
            except Exception as close_error:
                print(f"Error closing browser: {close_error}")
            browser_instance = None
        
        if playwright_instance:
            try:
                playwright_instance.stop()
            except Exception as stop_error:
                print(f"Error stopping playwright: {stop_error}")
            playwright_instance = None
        
        raise e


@app.route('/search', methods=['POST'])
def search():
    """Search for products on Made-in-China"""
    # Support both old format (search_text) and new format (sku, english, russian)
    search_text = request.json.get('search_text', '')
    sku = request.json.get('sku', '')
    english = request.json.get('english', '')
    russian = request.json.get('russian', '')
    use_local_file = request.json.get('use_local_file', False)
    use_browser = request.json.get('use_browser', False)
    
    # Determine search texts for different tabs
    search_queries = {}
    if sku:
        search_queries['sku'] = sku
    if english:
        search_queries['english'] = english
    if russian:
        search_queries['russian'] = russian
    if search_text:  # Fallback to old format
        search_queries['main'] = search_text
    
    if not search_queries:
        return jsonify({'error': 'At least one search parameter is required'}), 400
    
    try:
        if use_local_file:
            # Use local HTML file from pages/ directory
            html_file_path = os.path.join('pages', 'search_page.html')
            if not os.path.exists(html_file_path):
                return jsonify({'error': f'Local file not found: {html_file_path}. Please save the search page HTML manually.'}), 400
            
            print(f"Reading from local file: {html_file_path}")
            with open(html_file_path, 'r', encoding='utf-8') as f:
                html_content = f.read()
        elif use_browser:
            # Use Playwright with visible browser - open multiple tabs for different searches
            try:
                # Pass all search queries to fetch_with_browser
                # Returns list of HTML contents from all tabs
                all_html_contents = fetch_with_browser(search_queries, google_search_text=russian or english)
                
                # Parse products from ALL tabs and combine results
                all_products = []
                seen_urls = set()
                
                for html_info in all_html_contents:
                    print(f"\nParsing products from {html_info['type']} tab ({html_info['query']})...")
                    tab_products = parse_search_results(html_info['html'])
                    
                    # Add only unique products (based on URL)
                    for product in tab_products:
                        if product['url'] not in seen_urls:
                            seen_urls.add(product['url'])
                            all_products.append(product)
                    
                    print(f"  Found {len(tab_products)} products, {len(all_products)} unique total")
                
                return jsonify({
                    'success': True,
                    'products': all_products,
                    'tabs_searched': len(all_html_contents)
                })
                
            except Exception as e:
                import traceback
                traceback.print_exc()
                return jsonify({
                    'error': f'Browser automation failed: {str(e)}. Try using local file instead.'
                }), 500
        else:
            # Construct Made-in-China search URL
            encoded_search = quote_plus(search_text)
            search_url = f"https://www.made-in-china.com/productdirectory.do?subaction=hunt&style=b&mode=and&code=0&comProvince=nolimit&order=0&isOpenCorrection=1&org=top&keyword=&file=&searchType=0&word={encoded_search}"
            
            # Fetch search results page with requests
            print(f"Fetching page: {search_url}")
            response = requests.get(search_url, headers=HEADERS, timeout=15)
            response.raise_for_status()
            html_content = response.text
            
            # Check if we got blocked
            if 'captcha' in html_content.lower()[:2000]:
                return jsonify({
                    'error': 'Made-in-China blocked the request. Please enable "Open Browser" option and try again.',
                    'search_url': search_url,
                    'blocked': True
                }), 403
        
        # Parse products
        products = parse_search_results(html_content)
        
        return jsonify({
            'success': True,
            'products': products,
            'search_text': search_text
        })
        
    except Exception as e:
        print(f"Error during search: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500


def parse_search_results(html_content):
    """Parse search results from Made-in-China to extract product names and images"""
    soup = BeautifulSoup(html_content, 'html.parser')
    products = []
    
    # Save HTML for debugging
    with open('debug_search_page.html', 'w', encoding='utf-8') as f:
        f.write(html_content)
    print(f"Saved HTML to debug_search_page.html for inspection")
    
    # Method 1: Find product cards using Made-in-China structure
    # Made-in-China uses div.list-node for product cards
    product_nodes = soup.find_all('div', class_='list-node')
    print(f"Found {len(product_nodes)} product nodes")
    
    seen_urls = set()
    
    for node in product_nodes[:30]:  # Limit to first 30
        try:
            # Find product title in h2.product-name > a
            title_elem = node.find('h2', class_='product-name')
            if not title_elem:
                continue
            
            link = title_elem.find('a')
            if not link:
                continue
            
            title = link.get_text(strip=True)
            product_url = link.get('href', '')
            
            # Make URL absolute
            if product_url and not product_url.startswith('http'):
                if product_url.startswith('//'):
                    product_url = 'https:' + product_url
                elif product_url.startswith('/'):
                    product_url = 'https://www.made-in-china.com' + product_url
            
            # Skip duplicates
            if not product_url or product_url in seen_urls:
                continue
            
            # Find product image in div.prod-img
            img_container = node.find('div', class_='prod-img')
            img_elem = None
            if img_container:
                # Try to find img tag
                img_elem = img_container.find('img')
            
            img_src = ''
            if img_elem:
                # Try multiple attributes
                img_src = (img_elem.get('src', '') or 
                          img_elem.get('data-src', '') or 
                          img_elem.get('data-lazy-src', '') or
                          img_elem.get('data-original', ''))
            
            # Make image URL absolute
            if img_src and not img_src.startswith('http'):
                if img_src.startswith('//'):
                    img_src = 'https:' + img_src
                elif img_src.startswith('/'):
                    img_src = 'https://www.made-in-china.com' + img_src
            
            if title and product_url and img_src:
                seen_urls.add(product_url)
                products.append({
                    'title': title[:200],
                    'image': img_src,
                    'url': product_url
                })
        except Exception as e:
            print(f"Error parsing product node: {e}")
            continue
    
    print(f"Extracted {len(products)} products from Made-in-China nodes")
    
    if len(products) > 0:
        return products
    
    # Fallback: Try alternative method if main method fails
    all_product_links = soup.find_all('a', href=re.compile(r'/product/|/China-'))
    print(f"Found {len(all_product_links)} product links (fallback)")
    
    # Also try to find all images to understand the structure
    all_images = soup.find_all('img')
    print(f"Found {len(all_images)} total images in page")
    
    seen_urls = set()
    found_items = []  # Collect all items first
    
    # Fallback Method 2: Try finding by generic product links
    for link in all_product_links[:30]:
        product_url = link.get('href', '')
        
        # Make sure URL is absolute
        if product_url and not product_url.startswith('http'):
            if product_url.startswith('//'):
                product_url = 'https:' + product_url
            else:
                product_url = 'https://www.made-in-china.com' + product_url
        
        # Skip duplicates
        if not product_url or product_url in seen_urls:
            continue
        
        # Find title
        title = ''
        link_text = link.get_text(strip=True)
        if link_text and len(link_text) > 5:
            title = link_text
        
        # Try parent elements for title
        if not title:
            parent = link.parent
            for _ in range(3):
                if parent:
                    title_elem = parent.find(['h2', 'h3', 'h4'], class_=re.compile(r'title|name|product-name', re.I))
                    if title_elem:
                        title = title_elem.get_text(strip=True)
                        if len(title) > 5:
                            break
                    parent = parent.parent
        
        # Find image
        img = link.find('img')
        if not img:
            parent = link.parent
            for _ in range(3):
                if parent:
                    img = parent.find('img')
                    if img:
                        break
                    parent = parent.parent
        
        img_src = ''
        if img:
            img_src = (img.get('src', '') or 
                      img.get('data-src', '') or 
                      img.get('data-lazy-src', '') or
                      img.get('data-original', ''))
            
            # Use alt as fallback for title
            if not title or len(title) <= 5:
                alt_title = img.get('alt', '') or img.get('title', '')
                if len(alt_title) > 5:
                    title = alt_title
            
            # Make sure image URL is absolute
            if img_src and not img_src.startswith('http'):
                if img_src.startswith('//'):
                    img_src = 'https:' + img_src
                elif img_src.startswith('/'):
                    img_src = 'https://www.made-in-china.com' + img_src
        
        if title and product_url and img_src:
            seen_urls.add(product_url)
            products.append({
                'title': title[:200],
                'image': img_src,
                'url': product_url
            })
            
            if len(products) >= 30:
                break
    
    print(f"Total products extracted: {len(products)}")
    return products


@app.route('/download', methods=['POST'])
def download():
    """Download all images from a product page"""
    product_url = request.json.get('product_url', '')
    search_text = request.json.get('search_text', '')
    
    if not product_url:
        return jsonify({'error': 'Product URL is required'}), 400
    
    if not search_text:
        search_text = 'downloaded'
    
    # Create output folder with search text as name
    # Sanitize folder name
    folder_name = re.sub(r'[<>:"/\\|?*]', '_', search_text)
    output_folder = os.path.join('downloaded_images', folder_name)
    
    try:
        # Download images using the existing logic
        result = download_product_images(product_url, output_folder)
        return jsonify(result)
    except Exception as e:
        return jsonify({'error': str(e)}), 500


def download_product_images(product_url, output_folder):
    """Download all images from Made-in-China product page"""
    # Create output folder if it doesn't exist
    if not os.path.exists(output_folder):
        os.makedirs(output_folder)
    
    try:
        # Fetch the page
        response = requests.get(product_url, headers=HEADERS, timeout=15)
        response.raise_for_status()
        html_content = response.text
        
        # Parse HTML
        soup = BeautifulSoup(html_content, 'html.parser')
        
        # Made-in-China stores product images in img.J-picImg-zoom-in tags
        image_urls = []
        
        # Find all product images with class J-picImg-zoom-in
        main_images = soup.find_all('img', class_='J-picImg-zoom-in')
        print(f"Found {len(main_images)} images with class J-picImg-zoom-in")
        
        for img in main_images:
            src = img.get('src', '')
            if src:
                # Make URL absolute
                if src.startswith('//'):
                    src = 'https:' + src
                elif src.startswith('/'):
                    src = 'https://www.made-in-china.com' + src
                
                # Only add valid image URLs
                if src.startswith('http') and 'image.made-in-china.com' in src:
                    image_urls.append(src)
        
        print(f"Total product images found: {len(image_urls)}")
        
        if len(image_urls) == 0:
            return {
                'success': False,
                'message': 'No images found on the product page',
                'downloaded': 0
            }
        
        # Download each image
        downloaded_count = 0
        for idx, url in enumerate(image_urls, 1):
            try:
                # Extract unique ID from URL path
                # URL format: //image.made-in-china.com/202f0j00AeRqvnYtEVzF/Product-Name.webp
                url_parts = url.split('/')
                if len(url_parts) >= 2:
                    # Get unique ID (second to last part)
                    unique_id = url_parts[-2] if len(url_parts) > 1 else str(idx)
                    # Always save as JPG (convert webp to jpg)
                    filename = f"{unique_id}.jpg"
                else:
                    filename = f"image_{idx}.jpg"
                
                filepath = os.path.join(output_folder, filename)
                
                # Skip if already downloaded
                if os.path.exists(filepath):
                    continue
                
                # Download image
                img_response = requests.get(url, headers=HEADERS, timeout=10)
                img_response.raise_for_status()
                
                # Convert webp to jpg if needed
                try:
                    # Open image with Pillow
                    img = Image.open(BytesIO(img_response.content))
                    
                    # Convert to RGB if needed (webp can have alpha channel)
                    if img.mode in ('RGBA', 'LA', 'P'):
                        # Create white background
                        background = Image.new('RGB', img.size, (255, 255, 255))
                        if img.mode == 'P':
                            img = img.convert('RGBA')
                        background.paste(img, mask=img.split()[-1] if img.mode in ('RGBA', 'LA') else None)
                        img = background
                    elif img.mode != 'RGB':
                        img = img.convert('RGB')
                    
                    # Save as JPG
                    img.save(filepath, 'JPEG', quality=95, optimize=True)
                except Exception as convert_error:
                    # If conversion fails, save original
                    with open(filepath, 'wb') as f:
                        f.write(img_response.content)
                
                downloaded_count += 1
                
            except Exception as e:
                continue
        
        return {
            'success': True,
            'message': f'Successfully downloaded {downloaded_count} images',
            'downloaded': downloaded_count,
            'folder': output_folder
        }
        
    except Exception as e:
        return {
            'success': False,
            'message': f'Error: {str(e)}',
            'downloaded': 0
        }


if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)
