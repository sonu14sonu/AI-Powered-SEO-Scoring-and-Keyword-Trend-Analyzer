from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from bs4 import BeautifulSoup
from huggingface_hub import InferenceClient
from webdriver_manager.chrome import ChromeDriverManager
from urllib.parse import urljoin, urlparse
import requests
import json
import os
import re
import time
import random
import sys

# Import trend analysis functions
from trend import get_trends_for_keywords

# Get absolute path to frontend folder
frontend_path = os.path.join(os.path.dirname(__file__), '..', 'frontend')
frontend_path = os.path.abspath(frontend_path)

app = Flask(__name__, static_folder=frontend_path, static_url_path='')
CORS(app)

# Hugging Face API Client
HF_TOKEN = os.getenv("FLOWER", "your-hf-token-here")

client = InferenceClient(
    model="mistralai/Mistral-7B-Instruct-v0.3",
    token=HF_TOKEN
)


def calculate_seo_score(metrics):
    """Weighted SEO score calculation"""
    weights = {
        "content_length": 0.05,
        "keyword_density": 0.1,
        "num_internal_links": 0.1,
        "num_external_links": 0.05,
        "has_meta_description": 0.1,
        "has_alt_text": 0.05,
        "avg_time_on_page_sec": 0.1,
        "bounce_rate": -0.1,
        "scroll_depth_percent": 0.05,
        "domain_authority": 0.1,
        "page_authority": 0.05,
        "backlink_count": 0.05,
        "ranking_improved": 0.05
    }
    score = sum(metrics.get(k, 0) * w for k, w in weights.items())
    return round(min(max(score, 0), 100), 2)


def analyze_page(url):
    """Extract SEO-related metrics for a single page"""
    try:
        response = requests.get(url, timeout=10)
        soup = BeautifulSoup(response.text, "html.parser")

        text = soup.get_text(separator=' ', strip=True)
        content_length = len(text)

        keywords = ["flower", "gift", "delivery", "online"]
        keyword_density = sum(text.lower().count(k) for k in keywords) / max(len(text.split()), 1) * 100

        internal_links = [a['href'] for a in soup.find_all('a', href=True)
                          if urlparse(a['href']).netloc == "" or urlparse(a['href']).netloc == urlparse(url).netloc]
        external_links = [a['href'] for a in soup.find_all('a', href=True)
                          if urlparse(a['href']).netloc not in ["", urlparse(url).netloc]]

        has_meta_description = 1 if soup.find("meta", attrs={"name": "description"}) else 0
        has_alt_text = 1 if soup.find("img", alt=True) else 0

        avg_time_on_page_sec = random.randint(60, 180)
        bounce_rate = round(random.uniform(20, 80), 2)
        scroll_depth_percent = round(random.uniform(20, 90), 1)
        domain_authority = random.randint(20, 90)
        page_authority = random.randint(20, 80)
        backlink_count = random.randint(5, 50)
        ranking_improved = random.choice([0, 1])

        metrics = {
            "content_length": content_length,
            "keyword_density": round(keyword_density, 2),
            "num_internal_links": len(internal_links),
            "num_external_links": len(external_links),
            "has_meta_description": has_meta_description,
            "has_alt_text": has_alt_text,
            "avg_time_on_page_sec": avg_time_on_page_sec,
            "bounce_rate": bounce_rate,
            "scroll_depth_percent": scroll_depth_percent,
            "domain_authority": domain_authority,
            "page_authority": page_authority,
            "backlink_count": backlink_count,
            "ranking_improved": ranking_improved
        }

        seo_score = calculate_seo_score(metrics)
        metrics["seo_score"] = seo_score
        return metrics
    except Exception as e:
        print(f"Error analyzing {url}: {e}")
        return None


def crawl_website(base_url, max_pages=8):
    """Crawl and analyze multiple internal pages"""
    visited = set()
    pages_data = []
    queue = [base_url]

    while queue and len(visited) < max_pages:
        current_url = queue.pop(0)
        if current_url in visited:
            continue
        visited.add(current_url)

        metrics = analyze_page(current_url)
        if metrics:
            pages_data.append({
                "url": current_url,
                "metrics": metrics
            })

        try:
            response = requests.get(current_url, timeout=10)
            soup = BeautifulSoup(response.text, "html.parser")
            for a in soup.find_all("a", href=True):
                href = urljoin(current_url, a["href"])
                if base_url in href and href not in visited:
                    queue.append(href)
        except:
            continue

    return pages_data


def scrape_homepage(url):
    """Scrape homepage full text using Selenium"""
    try:
        chrome_options = Options()
        chrome_options.add_argument("--headless")
        chrome_options.add_argument("--disable-gpu")
        chrome_options.add_argument("--no-sandbox")
        chrome_options.add_argument("--disable-dev-shm-usage")
        chrome_options.add_argument("--window-size=1920,1080")

        service = Service(ChromeDriverManager().install())
        driver = webdriver.Chrome(service=service, options=chrome_options)
        driver.get(url)
        time.sleep(3)
        html = driver.page_source
        driver.quit()

        soup = BeautifulSoup(html, "html.parser")
        title = soup.title.string.strip() if soup.title else ""
        description = ""
        meta_tag = soup.find("meta", attrs={"name": "description"})
        if meta_tag and "content" in meta_tag.attrs:
            description = meta_tag["content"]

        text_elements = soup.find_all(string=True)
        blacklist = ["script", "style", "head", "meta", "noscript"]
        extracted_text = []

        for t in text_elements:
            if t.parent.name not in blacklist:
                cleaned = t.strip()
                if cleaned and len(cleaned) > 1:
                    extracted_text.append(cleaned)

        full_text = " ".join(extracted_text)
        full_text = re.sub(r"\s+", " ", full_text)

        # Extract h1 and image alt texts for heuristic analysis
        h1_texts = [h1.get_text(strip=True) for h1 in soup.find_all("h1")]
        alt_texts = [img.get("alt", "") for img in soup.find_all("img") if img.get("alt")]

        return {
            "url": url,
            "title": title,
            "meta_description": description,
            "visible_text": full_text,
            "h1": h1_texts,
            "alt_texts": alt_texts,
            "content": full_text
        }
    except Exception as e:
        print(f"Error scraping homepage: {e}")
        return None


def generate_abstract_keywords(page_data):
    """Generate abstract user-intent keywords using Hugging Face API"""
    prompt = f"""
    Analyze the webpage content and classify the user's primary intent.

    User-intent categories:
    - Informational
    - Navigational
    - Commercial
    - Transactional
    - Local
    - Mixed
    - Unknown

    Then generate **10 abstract user-intent keywords (1–3 words)** based on the user's motivation.

    Rules:
    - NOT literal page words
    - NOT brand names
    - Must reflect search motivation
    - MUST vary based on detected intent

    If intent = Transactional → include: buy, best price, coupon, order, deals, premium, discount, shop, offer, subscription

    If intent = Commercial → include: compare, pricing, review, best options, alternatives, plans, evaluate

    If intent = Informational → include: how to, guide, tutorial, meaning, history, facts, explanation

    If intent = Navigational → include: official site, near me, app login, office location, contact

    If intent = Local → include: near me, city-based terms, directions, availability, local shops

    Return STRICT JSON ONLY:
    {{
      "user_intent": "<one category>",
      "confidence": <0–1>,
      "user_intent_keywords": [
        "kw1",
        "kw2",
        ...
      ]
    }}

    Title: {page_data['title']}
    Meta: {page_data['meta_description']}
    Content: {page_data['content'][:3000]}
    """

    try:
        response = client.chat_completion(
            messages=[{"role": "user", "content": prompt}],
            max_tokens=350,
            temperature=0.3
        )
        return response.choices[0].message["content"]
    except Exception as e:
        print(f"Error generating keywords: {e}")
        return json.dumps({"error": str(e)})


def analyze_keyword_trends(keywords, scraped=None, geo="", use_pytrends=True):
    """Analyze trends for generated keywords using trend.py"""
    try:
        if not keywords or len(keywords) == 0:
            print("No keywords provided for trend analysis")
            return {"success": False, "reason": "no_keywords", "trends": []}
        
        print(f"Analyzing trends for keywords: {keywords}")
        print(f"Keywords type: {type(keywords)}, length: {len(keywords)}")
        
        # Ensure keywords is a list of strings
        if isinstance(keywords, str):
            keywords = [keywords]
        
        keywords = [str(kw).strip() for kw in keywords if kw]
        
        if not keywords:
            print("No valid keywords after filtering")
            return {"success": False, "reason": "no_valid_keywords", "trends": []}
        
        print(f"Cleaned keywords: {keywords}")
        
        # Call trend analysis function - pass scraped data for heuristic fallback
        trend_results = get_trends_for_keywords(
            keywords=keywords,
            scraped=scraped,
            geo=geo,
            use_pytrends=use_pytrends
        )
        
        print(f"Trend results from trend.py: {trend_results}")
        
        # Format results for API response
        enriched_trends = []
        for kw, info in trend_results.items():
            print(f"Processing keyword '{kw}': {info}")
            
            if info.get("success"):
                if info.get("source") == "pytrends" and "slope" in info:
                    trend_score = max(-1.0, min(1.0, info["slope"] / (abs(info["slope"]) + 1e-9)))
                elif info.get("source") == "heuristic":
                    trend_score = float(info.get("heuristic_score", 0.0))
                else:
                    trend_score = 0.0
                
                enriched_trends.append({
                    "keyword": kw,
                    "status": info.get("status", "Unknown"),
                    "trend_score": trend_score,
                    "source": info.get("source"),
                    "details": info
                })
            else:
                enriched_trends.append({
                    "keyword": kw,
                    "status": "Unknown",
                    "trend_score": 0.0,
                    "source": "failed",
                    "reason": info.get("reason")
                })
        
        return {
            "success": True,
            "trends": sorted(enriched_trends, key=lambda x: x["trend_score"], reverse=True)
        }
    except Exception as e:
        print(f"Error analyzing keyword trends: {e}")
        import traceback
        traceback.print_exc()
        return {"success": False, "reason": str(e), "trends": []}


@app.route('/')
def serve_index():
    """Serve the frontend"""
    return send_from_directory(frontend_path, 'index.html')


@app.route('/<path:filename>')
def serve_static(filename):
    """Serve static files from frontend"""
    return send_from_directory(frontend_path, filename)


@app.route('/api/analyze', methods=['POST'])
def analyze():
    """Main analysis endpoint"""
    data = request.json
    base_url = data.get('url', '').strip()

    if not base_url:
        return jsonify({"error": "URL is required"}), 400

    if not base_url.startswith(('http://', 'https://')):
        base_url = 'https://' + base_url

    try:
        # Crawl website for SEO scores
        pages_data = crawl_website(base_url, max_pages=8)

        if not pages_data:
            return jsonify({"error": "Could not analyze website. Please check the URL."}), 400

        # Scrape homepage for keywords and content data
        homepage_data = scrape_homepage(base_url)

        keywords_result = {}
        trends_result = {}
        
        if homepage_data:
            # Generate abstract keywords from model
            abstract_output = generate_abstract_keywords(homepage_data)
            print(f"Raw keywords JSON from model: {abstract_output}")
            
            try:
                keywords_result = json.loads(abstract_output)
            except json.JSONDecodeError as e:
                print(f"Failed to parse keywords JSON: {e}")
                keywords_result = {"error": "Failed to parse keywords", "user_intent_keywords": []}
            
            user_intent_keywords = keywords_result.get("user_intent_keywords", [])
            
            print(f"Extracted keywords from model: {user_intent_keywords}")
            print(f"Keyword types: {[type(k) for k in user_intent_keywords]}")
            print(f"Number of keywords: {len(user_intent_keywords)}")
            
            # Pass keywords directly to trend.py for analysis
            if user_intent_keywords and isinstance(user_intent_keywords, list):
                print(f"Passing keywords to trend.py: {user_intent_keywords}")
                trends_result = analyze_keyword_trends(
                    keywords=user_intent_keywords,
                    scraped=homepage_data,  # Pass for heuristic fallback if pytrends fails
                    geo="",
                    use_pytrends=True
                )
                print(f"Trends result: {trends_result}")
            else:
                print("No valid keywords generated, skipping trend analysis")
                trends_result = {"success": False, "reason": "no_keywords_generated", "trends": []}
        else:
            print("Homepage data not available")
            trends_result = {"success": False, "reason": "no_homepage_data", "trends": []}

        return jsonify({
            "status": "success",
            "pages": pages_data,
            "keywords": keywords_result,
            "trends": trends_result,
            "total_pages": len(pages_data)
        })

    except Exception as e:
        print(f"Error in analyze endpoint: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


if __name__ == '__main__':
    app.run(debug=True, port=5000)