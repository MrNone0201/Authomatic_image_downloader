import os
import re
import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin

def download_images_from_url(product_url, output_folder='images'):
    """
    Download all images from Alibaba product page URL.
    
    Args:
        product_url: URL of the Alibaba product page
        output_folder: Folder where images will be saved
    """
    # Create output folder if it doesn't exist
    if not os.path.exists(output_folder):
        os.makedirs(output_folder)
    
    print(f"Fetching page: {product_url}")
    
    # Headers to mimic a browser request
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
        'Accept-Language': 'en-US,en;q=0.5',
        'Connection': 'keep-alive',
    }
    
    try:
        # Fetch the page
        response = requests.get(product_url, headers=headers, timeout=15)
        response.raise_for_status()
        html_content = response.text
        
        print("Page fetched successfully")
        
        # Parse HTML
        soup = BeautifulSoup(html_content, 'html.parser')
        
        # Find all divs with the specific class pattern containing images
        divs = soup.find_all('div', class_=re.compile(r'.*\[&>img\]:!id-w-auto.*'))
        
        # Also find all img tags within elements with data-testid="media-image"
        media_containers = soup.find_all('div', {'data-testid': 'media-image'})
        
        # Extract image URLs
        image_urls = set()
        
        # From specific div classes
        for div in divs:
            img = div.find('img')
            if img and img.get('src'):
                src = img['src']
                if src.startswith('//'):
                    src = 'https:' + src
                image_urls.add(src)
        
        # From media containers
        for container in media_containers:
            imgs = container.find_all('img')
            for img in imgs:
                if img.get('src'):
                    src = img['src']
                    if src.startswith('//'):
                        src = 'https:' + src
                    image_urls.add(src)
        
        # Convert set to list
        image_urls = list(image_urls)
        
        # Filter only high-quality JPG images (exclude thumbnails and icons)
        image_urls = [url for url in image_urls if '.jpg' in url.lower() and 'kf/' in url]
        
        print(f"Found {len(image_urls)} images to download")
        
        if len(image_urls) == 0:
            print("No images found. The page structure might be different.")
            print("Saving HTML for inspection...")
            with open('page_debug.html', 'w', encoding='utf-8') as f:
                f.write(html_content)
            print("HTML saved to 'page_debug.html' for debugging")
            return
        
        # Download each image
        for idx, url in enumerate(image_urls, 1):
            try:
                # Extract filename from URL
                filename = url.split('/')[-1].split('?')[0]
                # Remove size parameters from filename
                filename = filename.split('_')[0] + '.jpg'
                
                if not filename.endswith('.jpg'):
                    filename = f"image_{idx}.jpg"
                
                filepath = os.path.join(output_folder, filename)
                
                # Skip if already downloaded
                if os.path.exists(filepath):
                    print(f"⊘ Skipping {idx}/{len(image_urls)}: {filename} (already exists)")
                    continue
                
                # Download image
                print(f"Downloading {idx}/{len(image_urls)}: {filename}")
                img_response = requests.get(url, headers=headers, timeout=10)
                img_response.raise_for_status()
                
                # Save image
                with open(filepath, 'wb') as f:
                    f.write(img_response.content)
                
                print(f"✓ Saved: {filepath}")
                
            except Exception as e:
                print(f"✗ Error downloading {url}: {str(e)}")
        
        print(f"\nDownload complete! Images saved to '{output_folder}' folder")
        
    except Exception as e:
        print(f"Error fetching page: {str(e)}")


def download_images_from_html(html_file_path, output_folder='images'):
    """
    Download all images from local HTML file.
    
    Args:
        html_file_path: Path to the HTML file
        output_folder: Folder where images will be saved
    """
    # Create output folder if it doesn't exist
    if not os.path.exists(output_folder):
        os.makedirs(output_folder)
    
    # Read HTML file
    with open(html_file_path, 'r', encoding='utf-8') as file:
        html_content = file.read()
    
    # Parse HTML
    soup = BeautifulSoup(html_content, 'html.parser')
    
    # Find all divs with the specific class pattern
    divs = soup.find_all('div', class_=re.compile(r'.*\[&>img\]:!id-w-auto.*'))
    
    # Extract image URLs
    image_urls = []
    for div in divs:
        img = div.find('img')
        if img and img.get('src'):
            src = img['src']
            # Add https: if URL starts with //
            if src.startswith('//'):
                src = 'https:' + src
            image_urls.append(src)
    
    print(f"Found {len(image_urls)} images to download")
    
    # Download each image
    for idx, url in enumerate(image_urls, 1):
        try:
            # Extract filename from URL
            filename = url.split('/')[-1].split('?')[0]
            if not filename.endswith('.jpg'):
                filename = f"image_{idx}.jpg"
            
            filepath = os.path.join(output_folder, filename)
            
            # Download image
            print(f"Downloading {idx}/{len(image_urls)}: {filename}")
            response = requests.get(url, timeout=10)
            response.raise_for_status()
            
            # Save image
            with open(filepath, 'wb') as f:
                f.write(response.content)
            
            print(f"✓ Saved: {filepath}")
            
        except Exception as e:
            print(f"✗ Error downloading {url}: {str(e)}")
    
    print(f"\nDownload complete! Images saved to '{output_folder}' folder")


if __name__ == "__main__":
    # Choose mode: 'url' or 'file'
    mode = 'url'  # Change to 'file' to use local HTML file
    
    if mode == 'url':
        # Download from Alibaba product URL
        product_url = "https://www.alibaba.com/product-detail/SINOTRUK-HOWO-T7H-SITRAK-C7H-C9H_1601239903013.html?spm=a2700.galleryofferlist.normal_offer.d_title.750913a0uA0tgU&priceId=4c1ec8815cac4e9ca9d0c2e84b74a663"
        output_folder = "downloaded_images"
        download_images_from_url(product_url, output_folder)
    else:
        # Download from local HTML file
        html_file = "html_example.html"
        output_folder = "downloaded_images"
        download_images_from_html(html_file, output_folder)
