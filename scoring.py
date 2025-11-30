
import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse
import random
from tabulate import tabulate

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

    score = sum(metrics[k] * w for k, w in weights.items())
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

        # Simulated engagement/authority metrics (for demo)
        avg_time_on_page_sec = random.randint(60, 180)
        bounce_rate = round(random.uniform(20, 80), 2)
        scroll_depth_percent = round(random.uniform(20, 90), 1)
        domain_authority = random.randint(20, 90)
        page_authority = random.randint(20, 80)
        backlink_count = random.randint(5, 50)
        serp_position_before = random.randint(5, 50)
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
            "serp_position_before": serp_position_before,
            "ranking_improved": ranking_improved
        }

        seo_score = calculate_seo_score(metrics)
        metrics["seo_score"] = seo_score
        return metrics

    except Exception as e:
        print(f"⚠️ Error analyzing {url}: {e}")
        return None

def crawl_website(base_url, max_pages=10):
    """Crawl and analyze multiple internal pages"""
    visited = set()
    pages_data = []
    queue = [base_url]

    print(f"\n🔍 Visiting website: {base_url}\n")

    while queue and len(visited) < max_pages:
        current_url = queue.pop(0)
        if current_url in visited:
            continue
        visited.add(current_url)

        metrics = analyze_page(current_url)
        if metrics:
            pages_data.append([current_url] + list(metrics.values()))
            score = metrics["seo_score"]
            if score >= 70:
                color = "🟢 Excellent"
            elif score >= 50:
                color = "🟡 Average"
            else:
                color = "🔴 Needs Improvement"
            print(f"⭐ {current_url} → SEO Score: {score} ({color})")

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

if __name__ == "__main__":
    base_url = input("Enter the website URL to analyze: ").strip()
    data = crawl_website(base_url, max_pages=8)

    headers = [
        "URL", "content_length", "keyword_density", "num_internal_links", "num_external_links",
        "has_meta_description", "has_alt_text", "avg_time_on_page_sec", "bounce_rate",
        "scroll_depth_percent", "domain_authority", "page_authority", "backlink_count",
        "serp_position_before", "ranking_improved", "seo_score"
    ]

    print("\n\n📊 FINAL SEO ANALYSIS REPORT (Vertical View)\n")

    for page_data in data:
        print("-" * 80)
        print(f"URL: {page_data[0]}")
        for h, v in zip(headers[1:], page_data[1:]):
            print(f"{h}: {v}")
        print("-" * 80 + "\n")

    print("✅ Completed SEO analysis for website.\n")
