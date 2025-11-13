"""
Скрипт для получения HTML страницы Alibaba с помощью реального браузера
Обходит блокировки благодаря полной эмуляции браузера
"""
import asyncio
from playwright.async_api import async_playwright
import sys
from urllib.parse import quote_plus

async def fetch_alibaba_page(search_text, output_file='pages/search_page.html'):
    """Fetch Alibaba search page using Playwright"""
    
    # Construct search URL
    encoded_search = quote_plus(search_text)
    search_url = f"https://www.alibaba.com/products/{encoded_search}.html"
    
    print(f"Fetching: {search_url}")
    
    async with async_playwright() as p:
        # Launch browser (not headless to avoid detection)
        browser = await p.chromium.launch(
            headless=False,  # Показываем браузер
            args=[
                '--disable-blink-features=AutomationControlled',
                '--disable-dev-shm-usage',
                '--no-sandbox'
            ]
        )
        
        # Create context with realistic settings
        context = await browser.new_context(
            viewport={'width': 1920, 'height': 1080},
            user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            locale='en-US',
            timezone_id='America/New_York'
        )
        
        # Remove automation indicators
        await context.add_init_script("""
            Object.defineProperty(navigator, 'webdriver', {
                get: () => undefined
            });
        """)
        
        page = await context.new_page()
        
        try:
            # Navigate to page
            print("Loading page...")
            await page.goto(search_url, wait_until='networkidle', timeout=60000)
            
            # Wait for products to load
            print("Waiting for products...")
            await page.wait_for_selector('a[href*="product-detail"]', timeout=30000)
            
            # Scroll to load lazy images
            print("Scrolling to load images...")
            for i in range(3):
                await page.evaluate('window.scrollBy(0, window.innerHeight)')
                await asyncio.sleep(1)
            
            # Get HTML
            html_content = await page.content()
            
            # Save to file
            with open(output_file, 'w', encoding='utf-8') as f:
                f.write(html_content)
            
            print(f"✓ Page saved to: {output_file}")
            print(f"✓ HTML size: {len(html_content)} bytes")
            
            # Keep browser open for manual CAPTCHA solving if needed
            print("\nIf you see CAPTCHA, solve it and press Enter...")
            input("Press Enter when ready (or Ctrl+C to close)...")
            
        except Exception as e:
            print(f"✗ Error: {e}")
            raise
        finally:
            await browser.close()

if __name__ == '__main__':
    if len(sys.argv) > 1:
        search_text = ' '.join(sys.argv[1:])
    else:
        search_text = input("Enter search text: ")
    
    asyncio.run(fetch_alibaba_page(search_text))
