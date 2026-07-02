import os
import requests

GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
GROQ_MODEL = "llama-3.3-70b-versatile"


def _call_groq(prompt):
    api_key = os.environ.get("GROQ_API_KEY", "")
    if not api_key:
        return None, "No GROQ_API_KEY set. Add it to your .env file to enable AI generation."
    try:
        resp = requests.post(
            GROQ_URL,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": GROQ_MODEL,
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0.7,
            },
            timeout=30,
        )
        resp.raise_for_status()
        data = resp.json()
        text = data["choices"][0]["message"]["content"]
        return text.strip(), None
    except Exception as e:
        return None, f"AI generation failed: {e}"


def generate_proposal(client_name, project_title, project_description, skills, budget, timeline, tone):
    prompt = f"""Write a professional freelance project proposal.
Client: {client_name}
Project Title: {project_title}
Description: {project_description}
Relevant Skills: {skills}
Budget: {budget}
Timeline: {timeline}
Tone: {tone}

Write a complete, persuasive proposal a freelancer could send directly to the client. Include a greeting, an understanding of the project, why I'm a good fit, approach, budget/timeline summary, and a closing call to action. Do not use placeholder brackets."""
    return _call_groq(prompt)


def generate_cover_letter(job_title, company_name, experience, skills, portfolio_url):
    prompt = f"""Write a professional freelance cover letter / job application letter.
Job Title: {job_title}
Company: {company_name}
My Experience: {experience}
My Skills: {skills}
Portfolio: {portfolio_url}

Write a complete, compelling cover letter ready to send. Include greeting, intro, relevant experience and skills, why I'm a fit for this role, mention the portfolio link, and a closing. Do not use placeholder brackets."""
    return _call_groq(prompt)


def generate_gig_description(service_category, skills, experience_level, delivery_time, features, revisions):
    prompt = f"""You are a professional Fiverr/Upwork gig copywriter.

Generate a complete gig listing for:
Service Category: {service_category}
Skills: {skills}
Experience Level: {experience_level}
Delivery Time: {delivery_time}
Key Features: {features}
Revisions: {revisions}

Return ONLY a JSON object with exactly these keys (no markdown, no backticks, no extra commentary before or after the JSON):
{{
  "description": "A compelling 150-200 word gig description that sells the service",
  "seo_keywords": "10-15 comma-separated SEO keywords for this gig",
  "faq_suggestions": "3 FAQ items formatted as Q: ... A: ... each on new lines"
}}"""
    text, error = _call_groq(prompt)
    if error:
        return None, None, None, error
    try:
        import json, re
        match = re.search(r"\{.*\}", text, re.DOTALL)
        clean = match.group(0) if match else text
        data = json.loads(clean, strict=False)
        return data.get("description", ""), data.get("seo_keywords", ""), data.get("faq_suggestions", ""), None
    except Exception as e:
        print(f"[gig JSON parse failed] {e}\nRaw text: {text}")
        return text, "", "", "AI response wasn't valid JSON, showing raw output instead."


def generate_pricing_suggestions(hourly_rate, estimated_hours, complexity, urgency, additional, tax, base_price, final_price):
    prompt = f"""You are a freelance pricing consultant.

Analyze this project pricing:
Hourly Rate: ${hourly_rate}
Estimated Hours: {estimated_hours}
Project Complexity: {complexity}
Urgency: {urgency}
Additional Charges: ${additional}
Tax: {tax}%
Base Price: ${base_price}
Final Price: ${final_price}

Return ONLY a JSON object (no markdown, no backticks):
{{
  "suggested_price": <number only, your recommended final price>,
  "delivery_time": "your recommended delivery time as a string",
  "market_analysis": "2-3 sentences on market positioning and competitiveness",
  "improvement_tips": "3 specific tips to improve service value and pricing power, as bullet points"
}}"""
    text, error = _call_groq(prompt)
    if error:
        return None, error
    try:
        import json, re
        match = re.search(r"\{.*\}", text, re.DOTALL)
        clean = match.group(0) if match else text
        data = json.loads(clean, strict=False)
        return data, None
    except Exception:
        return {"suggested_price": final_price, "delivery_time": "N/A", "market_analysis": text, "improvement_tips": ""}, None
def generate_client_reply(client_message, tone):
    prompt = f"""You are a professional freelancer replying to a client message.

Client's Message: {client_message}
Desired Tone: {tone}

Write a complete, ready-to-send reply to the client. Do not use placeholder brackets. Keep it professional and directly address what the client said."""
    return _call_groq(prompt)


def generate_contract(client_name, freelancer_name, project_scope, timeline, payment_terms, terms_conditions):
    prompt = f"""Write a complete freelance service contract.

Client Name: {client_name}
Freelancer Name: {freelancer_name}
Project Scope: {project_scope}
Timeline: {timeline}
Payment Terms: {payment_terms}
Terms & Conditions: {terms_conditions}

Write a complete, professional, ready-to-use freelance contract including sections for parties involved, scope of work, timeline, payment terms, terms and conditions, and a signature section. Do not use placeholder brackets."""
    return _call_groq(prompt)