from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from bs4 import BeautifulSoup
from huggingface_hub import InferenceClient
from webdriver_manager.chrome import ChromeDriverManager
import re, time, os, json

# -------------------------------
# SETUP: Hugging Face API Client
# -------------------------------
HF_TOKEN = os.getenv("FLOWER")

if not HF_TOKEN:
    raise ValueError("❌ Hugging Face API key not found. Set FLOWER variable first.")

client = InferenceClient(
    model="mistralai/Mistral-7B-Instruct-v0.3",
    token=HF_TOKEN
)


# -------------------------------
# STEP 1: Scrape FULL PAGE TEXT
# -------------------------------
def scrape_full_text(url):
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

    extracted_text = []
    blacklist = ["script", "style", "head", "meta", "noscript"]

    for t in text_elements:
        if t.parent.name not in blacklist:
            cleaned = t.strip()
            if cleaned and len(cleaned) > 1:
                extracted_text.append(cleaned)

    full_text = " ".join(extracted_text)
    full_text = re.sub(r"\s+", " ", full_text)

    return {
        "url": url,
        "title": title,
        "description": description,
        "content": full_text
    }


# -------------------------------
# STEP 2: User Intent Classification
# -------------------------------
def classify_intent(page_data):
    prompt = f"""
    You are a user intent classifier.

    Analyze the webpage content and classify the *primary user intent*.

    User-intent categories:
    1) Informational
    2) Navigational
    3) Commercial
    4) Transactional
    5) Local
    6) Mixed
    7) Unknown

    Return JSON:
    {{
      "user_intent": "<one category>",
      "score": "<confidence 0-1>",
      "justification": "<short reasoning>"
    }}

    URL: {page_data['url']}
    Title: {page_data['title']}
    Meta: {page_data['description']}

    Content:
    {page_data['content'][:3000]}
    """

    print("\n🚀 Querying Hugging Face API for intent...")

    response = client.chat_completion(
        messages=[{"role": "user", "content": prompt}],
        max_tokens=350,
        temperature=0.3
    )

    return response.choices[0].message["content"]


# -------------------------------
# STEP 3: Generate Top Ranking Keywords
# -------------------------------
def generate_keywords(page_data, detected_intent):

    prompt = f"""
    You are an SEO and keyword analysis expert.

    Based on the following page content and detected user intent, suggest *top ranking keywords* aligned with SEO.

    Detected Intent: {detected_intent}

    Return only list format:

    - keyword1
    - keyword2
    - keyword3
    ...

    Content:
    {page_data['content'][:3000]}
    """

    print("\n🚀 Querying Hugging Face API for keywords...")

    response = client.chat_completion(
        messages=[{"role": "user", "content": prompt}],
        max_tokens=250,
        temperature=0.9
    )

    return response.choices[0].message["content"]


# -------------------------------
# STEP 4: Generate Abstract User Intent Keywords
# -------------------------------
def generate_abstract_keywords(page_data):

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

    Then generate **10 abstract user-intent keywords (1–3 words)** based on the user’s motivation.

    Rules:
    - NOT literal page words
    - NOT brand names
    - Must reflect search motivation
    - MUST vary based on detected intent

    If intent = Transactional → include purchase-oriented keyword themes such as:
    - buy
    - best price
    - coupon
    - order
    - deals
    - premium
    - discount
    - shop
    - offer
    - subscription

    If intent = Commercial → include comparison / research-driven themes like:
    - compare
    - pricing
    - review
    - best options
    - alternatives
    - plans
    - evaluate

    If intent = Informational → include learning-focused themes like:
    - how to
    - guide
    - tutorial
    - meaning
    - history
    - facts
    - explanation

    If intent = Navigational → include destination / brand-seek keywords:
    - official site
    - near me
    - app login
    - office location
    - contact

    If intent = Local → include:
    - near me
    - city-based terms
    - directions
    - availability
    - local shops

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
    Meta: {page_data['description']}
    Content: {page_data['content'][:3000]}
    """

    response = client.chat_completion(
        messages=[{"role": "user", "content": prompt}],
        max_tokens=350,
        temperature=0.3
    )

    return response.choices[0].message["content"]


# -------------------------------
# MAIN
# -------------------------------
# -------------------------------
# MAIN
# -------------------------------
# -------------------------------
# MAIN
# -------------------------------
if __name__ == "__main__":
    url = input("Enter homepage URL: ").strip()

    page_data = scrape_full_text(url)

    # ---- Intent classification ----
    intent_output = classify_intent(page_data)

    try:
        parsed = json.loads(intent_output)
        detected_intent = parsed.get("user_intent", "")
    except:
        detected_intent = ""

    # ---- Abstract keywords ----
    abstract_output = generate_abstract_keywords(page_data)

    # ✅ PRINT ONLY ABSTRACT USER-INTENT KEYWORDS
    try:
        abstract_json = json.loads(abstract_output)
        abstract_keywords = abstract_json.get("user_intent_keywords", [])

        print("\n✅ Abstract Keywords:")
        for kw in abstract_keywords:
            print("-", kw)

    except:
        print("\n❌ Could not parse abstract output.")
