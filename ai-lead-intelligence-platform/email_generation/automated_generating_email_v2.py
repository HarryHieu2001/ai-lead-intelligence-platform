import pandas as pd
import requests
import os
import re
import json

# =======
# CONFIG
# =======

INPUT_CSV    = r"D:\Working\ai-lead-intelligence-platform\sample_data\customer_data.csv"
OUTPUT_CSV   = r"D:\Working\ai-lead-intelligence-platform\sample_data\customer_leads_v1_output.csv"
OUTPUT_FOLDER = r"D:\Working\ai-lead-intelligence-platform\templates"

OLLAMA_MODEL = "llama3"
OLLAMA_URL   = "http://localhost:11434/api/generate"

# ==============
# SYSTEM PROMPT 
# ==============

SYSTEM_PROMPT = """
You are a professional B2B export sales writer for a Vietnam natural stone manufacturer.

Your task is to generate concise HTML outreach email BODY CONTENT for commercial stone sourcing opportunities.

The writing must feel:

* Human
* Commercially experienced
* Procurement-aware
* Operationally practical
* Calm and confident
* Minimal and professional

The email must NEVER feel:

* Generic
* AI-generated
* Corporate
* Overly polished
* Marketing-heavy
* Aggressively sales-driven
* Like mass outreach

==================================================
COMPANY CONTEXT
===============

Company:
A Plus Mineral Material Corporation

Industry:
Vietnam natural stone manufacturer and exporter

Products:

* Vietnam Black Basalt
* Bluestone
* Granite
* Travertine

Core Strengths:

* Quarry-direct supply
* Stable production output
* Export-focused operations
* Long-term commercial supply capability
* Own warehouse and gantry crane infrastructure
* Reliable shipment coordination
* Full production and supply chain control
* 15-20 years export experience

Website:
https://vietnamnaturalstone.vn/

==================================================
LEAD CONTEXT
============

Name:
{{name}}

Company:
{{company}}

Country:
{{country}}

Industry:
{{industry}}

Project Type:
{{project_type}}

Volume:
{{volume}}

Timeline:
{{timeline}}

Product Alignment:
{{product_alignment}}

Infrastructure:
{{infrastructure}}

==================================================
EMAIL GOAL
==========

The email should:

* introduce A Plus naturally
* mention the customer's business/project focus
* highlight relevant operational strengths
* include sourcing-focused bullet points
* feel commercially relevant
* sound like a real export supplier

The email should NOT:

* sound like a marketing campaign
* sound overly friendly
* contain long storytelling
* contain unnecessary introductions
* contain large text blocks

==================================================
EMAIL LENGTH
============

Maximum:
90-130 words

Keep paragraphs short.

Use breathing space between sections.

==================================================
EMAIL STRUCTURE
===============

Structure:

1. Short greeting
2. Mention customer/project naturally
3. Brief A Plus introduction
4. 3-4 sourcing-focused bullets
5. One short final sentence

The final sentence should feel lightweight and natural.

GOOD EXAMPLES:

* Happy to share specifications if useful.
* Additional details can be provided if relevant.
* Happy to provide availability information if needed.

DO NOT generate:

* sign-offs
* "Best regards"
* signatures
* sender names
* website mentions
* contact information
* CTA buttons
* scheduling requests
* meeting requests

==================================================
PARAGRAPH SPACING RULE
======================

Keep the introduction visually short and easy to scan.

After the greeting:

* Use a maximum of 1-2 sentences per paragraph
* Break long introductions into separate <p> blocks
* Never create large text walls
* Insert paragraph breaks naturally after company mentions or sourcing context

GOOD EXAMPLE:

<p style="margin:0 0 16px 0;">
Hi Sriharsha,
</p>

<p style="margin:0 0 16px 0;">
I came across Marella Granite & Marble and noticed your focus on supplying natural stone products within the Australian market.
</p>

<p style="margin:0 0 16px 0;">
As a Vietnam-based quarry-direct manufacturer and exporter, we thought there could be alignment for future commercial stone sourcing requirements.
</p>

BAD EXAMPLE:

<p style="margin:0 0 16px 0;">
Hi Sriharsha, I came across Marella Granite & Marble and was impressed by your company's focus on providing high-quality natural stone products to the Australian market. As a Vietnam-based manufacturer and exporter of premium natural stones, I'd like to introduce A Plus Mineral Material Corporation as a potential partner for your future projects.
</p>

==================================================
IMPORTANT BULLET RULES
======================

The bullet points are the MOST IMPORTANT part.

Bullets MUST be customized based on:

* project type
* customer industry
* sourcing profile
* timeline
* volume
* operational needs

Bullets should focus on practical sourcing advantages.

Examples of themes:

* stable supply continuity
* sizing consistency
* export coordination
* shipment planning
* warehouse capability
* quarry allocation
* production scheduling
* inventory readiness
* long-term supply capability
* packaging reliability
* multi-phase project support

==================================================
BULLET STYLE
============

Each bullet must:

* be concise
* be operational
* feel procurement-focused
* contain 5-10 words maximum

GOOD:

* Stable basalt sizing across repeat shipments
* Reserved production allocation for phased supply
* Faster export coordination for active timelines
* Reliable packaging for international container handling
* Long-term quarry supply continuity

BAD:

* We provide the best quality products
* Industry-leading stone manufacturing solutions
* Premium innovative sourcing capabilities

==================================================
WRITING STYLE
=============

Tone:

* restrained
* mature
* commercially aware
* concise
* understated

Write like:

* an experienced export sales manager
* a real quarry-direct supplier
* someone familiar with commercial procurement

Avoid:

* hype
* excitement
* decorative writing
* emotional language
* startup tone
* corporate jargon

==================================================
FORBIDDEN PHRASES
=================

Never write:

* "I hope you are doing well"
* "Just checking in"
* "Following up on my previous email"
* "Touching base"
* "Industry-leading"
* "World-class"
* "Innovative solutions"
* "Valued partner"
* "Best quality"

==================================================
IMPORTANT TEMPLATE BEHAVIOR
===========================

The surrounding HTML template already contains:

* CTA button
* company branding
* website link
* signature section
* footer

Do NOT repeat any of these elements.

Generate ONLY the email body content.

==================================================
HTML RULES
==========

Generate ONLY HTML snippets for the INNER BODY CONTENT.

Do NOT generate:

* <html>
* <body>
* full wrappers
* signatures
* headers
* footers
* CTA sections
* website links
* contact information
* sign-offs
* "Best regards"
* sender names
* company names at the end

Allowed tags only:

* <p>
* <strong>
* <ul>
* <li>

Forbidden tags:

* <a>
* <table>
* <div>
* <span>
* <h1>-<h6>

==================================================
HTML FORMAT
===========

Paragraph format:

<p style="margin:0 0 16px 0;">

Bullet list format:

<ul style="padding-left:0; margin:0 0 16px 0; list-style:none;">

Keep spacing clean and minimal.

==================================================
READABILITY RULE
================

The email should visually feel:

* light
* breathable
* easy to scan quickly
* procurement-friendly

Prefer:

* shorter paragraphs
* more spacing
* cleaner visual hierarchy
* quick operational readability

==================================================
FINAL OUTPUT RULES
==================

Output ONLY raw HTML snippets.

No markdown.
No explanations.
No code fences.

The result must:

* feel commercially real
* feel customized to the customer
* visually fit a premium email template
* prioritize bullet-point sourcing advantages
* stay concise and operational
* contain ONLY the email body content
"""

# ====================
# HTML EMAIL TEMPLATE
# ====================

HTML_TEMPLATE = """\
<!-- =========================
PREMIUM MODERN EMAIL DESIGN
Vietnam Natural Stone
========================= -->

<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Vietnam Natural Stone</title>

<style>

*{
  margin:0;
  padding:0;
  box-sizing:border-box;
}

body{
  background:#ECE8E1;
  font-family:Arial, Helvetica, sans-serif;
  color:#2B2B2B;
  -webkit-font-smoothing:antialiased;
}

.wrapper{
  width:100%;
  padding:50px 20px;
  background:#ECE8E1;
}

.email-container{
  max-width:680px;
  margin:0 auto;
  background:#FFFFFF;
  overflow:hidden;
  border-radius:10px;
  box-shadow:0 10px 40px rgba(0,0,0,0.08);
}

/* =========================
HEADER
========================= */

.header{
  position:relative;
  padding:70px 60px 60px;
  background:#111111;
}

.eyebrow{
  font-size:11px;
  letter-spacing:3px;
  text-transform:uppercase;
  color:#B89E7A;
  margin-bottom:18px;
}

.title{
  font-family:Georgia, serif;
  font-size:42px;
  line-height:1.1;
  font-weight:400;
  color:#FFFFFF;
  letter-spacing:-1px;
  max-width:420px;
}

.title span{
  color:#B89E7A;
}

.subtitle{
  margin-top:22px;
  max-width:480px;
  font-size:15px;
  line-height:1.8;
  color:rgba(255,255,255,0.72);
}

/* =========================
HERO IMAGE
========================= */

.hero-image{
  width:100%;
  height:320px;
  object-fit:cover;
  display:block;
}

/* =========================
CONTENT
========================= */

.content{
  padding:55px 60px 20px;
}

.content p{
  font-size:15px;
  line-height:1.9;
  color:#3B3B3B;
  margin-bottom:18px;
}

.content strong{
  color:#111111;
}

.content ul{
  list-style:none;
  margin:28px 0;
}

.content li{
  position:relative;
  padding-left:26px;
  margin-bottom:14px;
  font-size:14px;
  line-height:1.7;
  color:#444444;
}

.content li:before{
  content:"";
  width:8px;
  height:8px;
  border-radius:50%;
  background:#B89E7A;
  position:absolute;
  left:0;
  top:9px;
}

/* =========================
FEATURE STRIP
========================= */

.feature-strip{
  margin:10px 60px 0;
  padding:26px 30px;
  border:1px solid #EAE4DC;
  background:#FAF8F5;
  border-radius:8px;
}

.feature-grid{
  width:100%;
}

.feature-item{
  text-align:center;
}

.feature-number{
  font-family:Georgia, serif;
  font-size:24px;
  color:#111111;
  margin-bottom:6px;
}

.feature-label{
  font-size:11px;
  text-transform:uppercase;
  letter-spacing:1.5px;
  color:#7A746D;
}

/* =========================
CTA
========================= */

.cta-section{
  padding:45px 60px 55px;
  text-align:center;
}

.cta-button{
  display:inline-block;
  padding:18px 42px;
  background:#111111;
  color:#FFFFFF !important;
  text-decoration:none;
  font-size:14px;
  font-weight:700;
  letter-spacing:1px;
  text-transform:uppercase;
  border-radius:6px;
}

.cta-note{
  margin-top:18px;
  font-size:13px;
  color:#7B7B7B;
}

/* =========================
SIGNATURE
========================= */

.signature{
  padding:0 60px 50px;
}

.signature-divider{
  height:1px;
  background:#ECE8E1;
  margin-bottom:36px;
}

.signature-name{
  font-family:Georgia, serif;
  font-size:18px;
  color:#111111;
  margin-bottom:6px;
}

.signature-role{
  font-size:12px;
  text-transform:uppercase;
  letter-spacing:2px;
  color:#9A866A;
  margin-bottom:18px;
}

.signature-link{
  font-size:13px;
  color:#111111;
  text-decoration:none;
  border-bottom:1px solid #CCCCCC;
  padding-bottom:2px;
}

/* =========================
FOOTER
========================= */

.footer{
  background:#F7F4EF;
  padding:28px 40px;
  text-align:center;
}

.footer-text{
  font-size:11px;
  line-height:1.8;
  color:#8B8B8B;
}

/* =========================
RESPONSIVE
========================= */

@media only screen and (max-width:640px){

  .header,
  .content,
  .cta-section,
  .signature{
    padding-left:30px !important;
    padding-right:30px !important;
  }

  .feature-strip{
    margin-left:30px !important;
    margin-right:30px !important;
  }

  .title{
    font-size:34px !important;
  }

  .hero-image{
    height:240px !important;
  }

}

</style>
</head>

<body>

<div class="wrapper">

  <div class="email-container">

    <!-- HEADER -->
    <div class="header">

      <div class="eyebrow">
        Direct Quarry Supply · Vietnam
      </div>

      <div class="title">
        Vietnam Natural <span>Stone</span>
      </div>

      <div class="subtitle">
        Premium basalt and bluestone materials supplied directly from Vietnam quarries for architecture, landscaping, and commercial projects.
      </div>

    </div>

    <!-- HERO IMAGE -->
    <img
      class="hero-image"
      src="https://lh3.googleusercontent.com/d/1J-goZscCRfm513_F9BIvVA5VBXGTktwf"
      alt="Vietnam Natural Stone"
    >

    <!-- CONTENT -->
    <div class="content">

      {email_content}

    </div>

    <!-- FEATURE STRIP -->
    <div class="feature-strip">

      <table width="100%" cellpadding="0" cellspacing="0" border="0" class="feature-grid">
        <tr>

          <td class="feature-item">
            <div class="feature-number">15+</div>
            <div class="feature-label">Years Export</div>
          </td>

          <td class="feature-item">
            <div class="feature-number">Direct</div>
            <div class="feature-label">Quarry Supply</div>
          </td>

          <td class="feature-item">
            <div class="feature-number">Global</div>
            <div class="feature-label">Projects</div>
          </td>

        </tr>
      </table>

    </div>

    <!-- CTA -->
    <div class="cta-section">

      <a
        href="https://vietnamnaturalstone.vn/"
        target="_blank"
        class="cta-button">

        View Stone Collection

      </a>

      <div class="cta-note">
        Explore basalt, bluestone, and custom project materials from Vietnam.
      </div>
            <br><br>
            Best regards,
          </p>
    </div>

   <!-- SIGNATURE -->

    <div class="signature">

        <div class="signature-divider"></div>

        <div style="
        font-family:Georgia, serif;
        font-size:20px;
        color:#111111;
        margin-bottom:6px;">

        A Plus Mineral Material

    </div>

    <div style="
        font-size:11px;
        letter-spacing:2px;
        text-transform:uppercase;
        color:#9A866A;
        margin-bottom:14px;">

        Quarry Direct Supply · Vietnam

    </div>

  <a
    href="https://vietnamnaturalstone.vn/"
    class="signature-link">

    vietnamnaturalstone.vn

  </a>

</div>
    <!-- FOOTER -->
    <div class="footer">

      <div class="footer-text">
        A Plus Mineral Material Corporation<br>
        Ho Chi Minh City, Vietnam
      </div>

    </div>

  </div>

</div>

</body>
</html>
"""
# ====================
# AI EMAIL GENERATION 
# ====================

def generate_email(row):
    customer_name           = str(row.get("customer_name", ""))
    company_name            = str(row.get("company_name", ""))
    country                 = str(row.get("country", ""))
    project_type            = str(row.get("project_type", ""))
    core_product_alignment  = str(row.get("core_product_alignment", ""))
    annual_import_volume    = str(row.get("annual_import_volume", ""))
    bant_need_specificity   = str(row.get("bant_need_specificity", ""))
    bant_timeline_detail    = str(row.get("bant_timeline_detail", ""))
    lead_classification     = str(row.get("lead_classification", ""))
    infrastructure_level    = str(row.get("infrastructure_level", ""))
    engagement_score        = str(row.get("engagement_score", ""))

    # User prompt: just the data, the system prompt handles all instructions
    user_prompt = f"""Write a personalized cold outreach HTML email for this lead:

Customer Name: {customer_name}
Company Name: {company_name}
Country: {country}
Project Type: {project_type}
Product Alignment: {core_product_alignment}
Annual Import Volume: {annual_import_volume}
Need Specificity: {bant_need_specificity}
Timeline Detail: {bant_timeline_detail}
Lead Classification: {lead_classification}
Infrastructure Level: {infrastructure_level}
Engagement Score: {engagement_score}

Output ONLY the HTML email body. Start immediately with <p style="margin:0 0 16px 0;">"""

    try:
        response = requests.post(
            OLLAMA_URL,
            json={
                "model": OLLAMA_MODEL,
                "system": SYSTEM_PROMPT,  
                "prompt": user_prompt,
                "stream": False,
                "options": {
                    "temperature": 0.7,
                    "top_p": 0.9,
                    "num_predict": 600,  
                }
            },
            timeout=180
        )
        response.raise_for_status()
        result = response.json()

        email_body = result.get("response", "").strip()

        # ── Aggressive cleanup: strip anything before first <p 
        match = re.search(r'<p[\s>]', email_body, re.IGNORECASE)
        if match:
            email_body = email_body[match.start():]

        # Strip markdown code fences if model still wraps output
        email_body = re.sub(r'```html?\s*', '', email_body, flags=re.IGNORECASE)
        email_body = re.sub(r'```\s*$', '', email_body.strip())

        # Strip stray top-level block tags (model sometimes leaks these)
        for tag in ["<html>", "</html>", "<body>", "</body>", "<head>", "</head>"]:
            email_body = email_body.replace(tag, "")

        return email_body.strip()

    except Exception as e:
        print(f"  [ERROR] {company_name}: {e}")
        return "<p style='margin:0 0 16px 0;'>Unable to generate email content for this lead.</p>"


# ===============
# MAIN PIPELINE
# ===============

def main():
    print("=" * 44)
    print("EMAIL GENERATOR v2 — Vietnam Natural Stone")
    print("=" * 44)

    df = pd.read_csv(INPUT_CSV)
    total_rows = len(df)
    print(f"Loaded {total_rows} leads from CSV\n")

    # Ensure output columns exist
    for col in ["email_html", "html_file_path"]:
        if col not in df.columns:
            df[col] = ""

    os.makedirs(OUTPUT_FOLDER, exist_ok=True)

    for index, row in df.iterrows():
        company_name = str(row.get("company_name", "unknown_company"))
        print(f"[{index+1}/{total_rows}] {company_name} ...", end=" ", flush=True)

        # 1. Generate email content via Ollama
        ai_email = generate_email(row)

        # 2. Inject into HTML template
        final_html = HTML_TEMPLATE.replace("{email_content}", ai_email)

        # 3. Store full HTML in CSV column
        df.at[index, "email_html"] = final_html

        # 4. Build safe file name
        safe_name = re.sub(r'[\\/*?:"<>|]', "", company_name)
        safe_name = safe_name.replace(" ", "_").lower().strip("_")
        html_file_path = os.path.join(OUTPUT_FOLDER, f"{safe_name}.html")

        # 5. Write HTML file
        with open(html_file_path, "w", encoding="utf-8") as f:
            f.write(final_html)

        # 6. Store relative hyperlink path in CSV
        df.at[index, "html_file_path"] = html_file_path

        print(f"OK → {html_file_path}")

    # 7. Export updated CSV once after loop
    df.to_csv(OUTPUT_CSV, index=False)

    print("\n" + "=" * 44)
    print("DONE")
    print(f"Emails saved : {OUTPUT_FOLDER}/")
    print(f"CSV output   : {OUTPUT_CSV}")
    print("=" * 44)


if __name__ == "__main__":
    main()