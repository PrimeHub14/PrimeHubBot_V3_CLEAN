from __future__ import annotations
import html
import re
import time
from urllib.parse import quote
from app.config import settings

def sanitize_slug(text: str) -> str:
    cleaned = re.sub(r'[^a-zA-Z0-9_]', '_', text.strip())
    return cleaned[:40]

def render_gemini_bridge_html(
    bot_username: str,
    utm_source: str = "meta",
    utm_campaign: str = "gemini",
    pixel_id: str | None = None,
) -> str:
    cache_buster = int(time.time())
    effective_bot = bot_username or settings.TELEGRAM_BOT_USERNAME or "PrimeHubUs_Bot"
    effective_pixel = pixel_id or settings.META_PIXEL_ID or "2035067993878515"

    raw_payload = f"meta_{utm_source}_{utm_campaign}".strip("_")
    payload = sanitize_slug(raw_payload) or "gemini"

    deep_link_12m = f"tg://resolve?domain={html.escape(effective_bot)}&start=meta_gemini12m_599"
    web_fallback_12m = f"https://t.me/{html.escape(effective_bot)}?start=meta_gemini12m_599"

    deep_link_6m = f"tg://resolve?domain={html.escape(effective_bot)}&start=meta_gemini6m_249"
    web_fallback_6m = f"https://t.me/{html.escape(effective_bot)}?start=meta_gemini6m_249"

    pixel_code = ""
    if effective_pixel:
        pixel_code = f"""
    <!-- Meta Pixel Code -->
    <script>
    !function(f,b,e,v,n,t,s)
    {{if(f.fbq)return;n=f.fbq=function(){{n.callMethod?
    n.callMethod.apply(n,arguments):n.queue.push(arguments)}};
    if(!f._fbq)f._fbq=n;n.push=n;n.loaded=!0;n.version='2.0';
    n.queue=[];t=b.createElement(e);t.async=!0;
    t.src=v;s=b.getElementsByTagName(e)[0];
    s.parentNode.insertBefore(t,s)}}(window, document,'script',
    'https://connect.facebook.net/en_US/fbevents.js');
    fbq('init', '{html.escape(effective_pixel)}');
    fbq('track', 'PageView');
    fbq('track', 'ViewContent', {{
      content_name: 'Google Gemini AI Pro & Plus Plans',
      content_category: 'AI Subscription',
      value: 249.00,
      currency: 'INR'
    }});
    </script>
    <noscript><img height="1" width="1" style="display:none"
    src="https://www.facebook.com/tr?id={html.escape(effective_pixel)}&ev=PageView&noscript=1"
    /></noscript>
    <!-- End Meta Pixel Code -->
        """
    else:
        pixel_code = """
    <script>
    window.fbq = function() { console.log('[Meta Pixel]', arguments); };
    </script>
        """

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
  <title>🎁 GOOGLE GEMINI AI — 12 Months Pro (₹599) & 6 Months Plus (₹249)</title>
  <meta name="description" content="Powerful Google AI at Unbeatable Prices: Gemini AI Pro 12M for ₹599 or Gemini AI Plus 6M (No Card Needed) for ₹249 on fresh Gmail. Instant Telegram Bot Delivery!">
  <meta property="og:title" content="GOOGLE GEMINI AI — 12 Months Pro (₹599) & 6 Months Plus (₹249)">
  <meta property="og:description" content="Choose between 12 Months Pro (5TB Storage) or 6 Months Plus (No Card Needed). Instant activation on fresh Gmail!">
  <meta property="og:image" content="https://primehubbotv3clean-production.up.railway.app/gemini-banner.jpg">
  <meta property="og:type" content="product">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:image" content="https://primehubbotv3clean-production.up.railway.app/gemini-banner.jpg">
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800;900&display=swap" rel="stylesheet">
  {pixel_code}
  <style>
    :root {{
      --bg: #05070e;
      --card-bg: rgba(15, 23, 42, 0.85);
      --card-border: rgba(59, 130, 246, 0.3);
      --primary: #2563eb;
      --pro-accent: #ef4444;
      --plus-accent: #10b981;
      --gold: #f59e0b;
      --text: #f8fafc;
      --text-muted: #94a3b8;
    }}
    * {{
      box-sizing: border-box;
      margin: 0;
      padding: 0;
      font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif;
      -webkit-tap-highlight-color: transparent;
    }}
    body {{
      background: radial-gradient(circle at 50% 0%, #1e1b4b 0%, #090d16 55%, #030712 100%);
      color: var(--text);
      min-height: 100vh;
      display: flex;
      flex-direction: column;
      align-items: center;
      padding: 12px 12px 110px;
      overflow-x: hidden;
    }}
    .container {{
      max-width: 600px;
      width: 100%;
      margin: 0 auto;
    }}

    /* Top Brand Header */
    .brand-header {{
      display: flex;
      align-items: center;
      justify-content: space-between;
      padding: 8px 14px;
      background: rgba(15, 23, 42, 0.8);
      border: 1px solid rgba(255, 255, 255, 0.1);
      border-radius: 999px;
      margin-bottom: 14px;
      backdrop-filter: blur(12px);
    }}
    .brand-logo-wrap {{
      display: flex;
      align-items: center;
      gap: 8px;
    }}
    .brand-crown {{
      font-size: 16px;
      line-height: 1;
    }}
    .brand-name {{
      font-size: 14px;
      font-weight: 900;
      letter-spacing: 0.5px;
      color: #ffffff;
    }}
    .brand-name span {{
      color: #60a5fa;
    }}
    .brand-verified {{
      display: inline-flex;
      align-items: center;
      gap: 5px;
      font-size: 11px;
      font-weight: 700;
      color: #34d399;
      background: rgba(16, 185, 129, 0.15);
      border: 1px solid rgba(16, 185, 129, 0.4);
      padding: 3px 10px;
      border-radius: 999px;
    }}

    /* Title Block */
    .badge {{
      display: inline-flex;
      align-items: center;
      gap: 6px;
      background: rgba(239, 68, 68, 0.15);
      border: 1px solid rgba(239, 68, 68, 0.45);
      color: #fca5a5;
      padding: 5px 14px;
      border-radius: 999px;
      font-size: 11px;
      font-weight: 800;
      text-transform: uppercase;
      letter-spacing: 0.6px;
      margin-bottom: 8px;
    }}
    .pulse-dot {{
      width: 8px;
      height: 8px;
      background: #ef4444;
      border-radius: 50%;
      box-shadow: 0 0 10px #ef4444;
      animation: pulse 1.8s infinite;
    }}
    @keyframes pulse {{
      0% {{ transform: scale(0.9); opacity: 0.8; }}
      50% {{ transform: scale(1.3); opacity: 1; }}
      100% {{ transform: scale(0.9); opacity: 0.8; }}
    }}
    .title {{
      font-size: 26px;
      font-weight: 900;
      line-height: 1.25;
      margin-bottom: 6px;
      background: linear-gradient(135deg, #ffffff 20%, #93c5fd 60%, #c084fc 100%);
      -webkit-background-clip: text;
      -webkit-text-fill-color: transparent;
      text-align: center;
    }}
    .subtitle {{
      color: var(--text-muted);
      font-size: 13px;
      line-height: 1.45;
      margin-bottom: 14px;
      text-align: center;
    }}

    /* Official Creative Banner Showcase */
    .hero-banner-card {{
      position: relative;
      border-radius: 18px;
      overflow: hidden;
      margin-bottom: 14px;
      border: 2px solid rgba(168, 85, 247, 0.5);
      box-shadow: 0 16px 40px rgba(0, 0, 0, 0.8), 0 0 35px rgba(168, 85, 247, 0.3);
      background: #090d16;
    }}
    .hero-banner-img {{
      width: 100%;
      height: auto;
      display: block;
      border-top-left-radius: 16px;
      border-top-right-radius: 16px;
    }}
    .poster-footer-bar {{
      display: flex;
      align-items: center;
      justify-content: center;
      gap: 6px;
      background: linear-gradient(90deg, rgba(15, 23, 42, 0.98), rgba(30, 27, 75, 0.98));
      border-top: 1px solid rgba(255, 255, 255, 0.1);
      padding: 10px 14px;
      font-size: 11.5px;
      font-weight: 700;
      color: #93c5fd;
      text-align: center;
    }}
    .poster-footer-bar span.hl {{
      color: #34d399;
    }}

    /* Fresh Account Crucial Notice */
    .fresh-account-alert {{
      background: linear-gradient(135deg, rgba(245, 158, 11, 0.15) 0%, rgba(239, 68, 68, 0.15) 100%);
      border: 1.5px solid rgba(245, 158, 11, 0.55);
      border-radius: 14px;
      padding: 12px 14px;
      margin-bottom: 16px;
      display: flex;
      align-items: flex-start;
      gap: 10px;
      box-shadow: 0 8px 20px rgba(0, 0, 0, 0.4);
    }}
    .alert-icon {{
      font-size: 20px;
      line-height: 1;
      flex-shrink: 0;
      margin-top: 1px;
    }}
    .alert-text {{
      font-size: 12px;
      color: #fef3c7;
      line-height: 1.45;
    }}
    .alert-text strong {{
      color: #fbbf24;
      font-weight: 800;
      text-transform: uppercase;
      letter-spacing: 0.3px;
    }}

    /* Urgency Timer & Stock Bar */
    .urgency-wrap {{
      background: rgba(15, 23, 42, 0.75);
      border: 1px solid rgba(255, 255, 255, 0.08);
      border-radius: 14px;
      padding: 10px 14px;
      margin-bottom: 18px;
    }}
    .timer-bar {{
      display: flex;
      align-items: center;
      justify-content: space-between;
      font-size: 12px;
      color: #fbbf24;
      margin-bottom: 8px;
      font-weight: 700;
    }}
    .countdown {{
      font-weight: 900;
      color: #f59e0b;
      font-variant-numeric: tabular-nums;
      font-size: 14px;
    }}
    .stock-header {{
      display: flex;
      justify-content: space-between;
      font-size: 11px;
      font-weight: 700;
      color: #cbd5e1;
      margin-bottom: 6px;
    }}
    .stock-highlight {{
      color: #f87171;
    }}
    .stock-track {{
      height: 7px;
      background: rgba(255, 255, 255, 0.1);
      border-radius: 999px;
      overflow: hidden;
    }}
    .stock-fill {{
      height: 100%;
      background: linear-gradient(90deg, #f59e0b, #ef4444);
      border-radius: 999px;
    }}

    /* Plan Cards Section */
    .plan-section-title {{
      font-size: 16px;
      font-weight: 900;
      text-align: center;
      margin-bottom: 14px;
      color: #e2e8f0;
      display: flex;
      align-items: center;
      justify-content: center;
      gap: 8px;
    }}
    .plans-grid {{
      display: flex;
      flex-direction: column;
      gap: 16px;
      margin-bottom: 22px;
    }}

    /* Individual Plan Card */
    .plan-card {{
      background: rgba(15, 23, 42, 0.85);
      backdrop-filter: blur(14px);
      border-radius: 20px;
      padding: 18px;
      position: relative;
      box-shadow: 0 12px 35px rgba(0, 0, 0, 0.6);
      transition: transform 0.2s ease, border-color 0.2s ease;
    }}
    
    /* 12M Pro Card (Red/Blue Glow) */
    .plan-card.pro-plan {{
      border: 2px solid rgba(239, 68, 68, 0.6);
      box-shadow: 0 12px 35px rgba(0, 0, 0, 0.6), 0 0 25px rgba(239, 68, 68, 0.2);
    }}
    /* 6M Plus Card (Green/Purple Glow) */
    .plan-card.plus-plan {{
      border: 2px solid rgba(16, 185, 129, 0.6);
      box-shadow: 0 12px 35px rgba(0, 0, 0, 0.6), 0 0 25px rgba(16, 185, 129, 0.2);
    }}

    .card-top-tag {{
      display: inline-block;
      font-size: 10.5px;
      font-weight: 800;
      padding: 4px 10px;
      border-radius: 999px;
      margin-bottom: 8px;
      text-transform: uppercase;
      letter-spacing: 0.4px;
    }}
    .tag-pro {{
      background: rgba(239, 68, 68, 0.2);
      border: 1px solid rgba(239, 68, 68, 0.6);
      color: #fca5a5;
    }}
    .tag-plus {{
      background: rgba(16, 185, 129, 0.2);
      border: 1px solid rgba(16, 185, 129, 0.6);
      color: #6ee7b7;
    }}

    .plan-header {{
      display: flex;
      justify-content: space-between;
      align-items: baseline;
      margin-bottom: 10px;
      border-bottom: 1px solid rgba(255, 255, 255, 0.08);
      padding-bottom: 10px;
    }}
    .plan-title {{
      font-size: 20px;
      font-weight: 900;
      color: #ffffff;
    }}
    .plan-duration {{
      font-size: 12px;
      color: #94a3b8;
    }}
    .price-wrap {{
      text-align: right;
    }}
    .price-strike {{
      font-size: 11.5px;
      color: #94a3b8;
      text-decoration: line-through;
    }}
    .price-bold {{
      font-size: 28px;
      font-weight: 900;
      line-height: 1;
    }}
    .price-pro {{
      color: #f87171;
      text-shadow: 0 0 18px rgba(239, 68, 68, 0.4);
    }}
    .price-plus {{
      color: #34d399;
      text-shadow: 0 0 18px rgba(16, 185, 129, 0.4);
    }}

    /* Card Requirement Callout */
    .requirement-callout {{
      border-radius: 10px;
      padding: 8px 12px;
      margin-bottom: 12px;
      font-size: 11.5px;
      font-weight: 700;
      display: flex;
      align-items: center;
      gap: 6px;
    }}
    .callout-pro {{
      background: rgba(239, 68, 68, 0.12);
      border: 1px solid rgba(239, 68, 68, 0.35);
      color: #fca5a5;
    }}
    .callout-plus {{
      background: rgba(16, 185, 129, 0.12);
      border: 1px solid rgba(16, 185, 129, 0.35);
      color: #6ee7b7;
    }}

    .plan-features {{
      list-style: none;
      margin-bottom: 16px;
    }}
    .plan-feature-item {{
      display: flex;
      align-items: flex-start;
      gap: 10px;
      padding: 6px 0;
      font-size: 12.5px;
      line-height: 1.4;
      border-bottom: 1px solid rgba(255, 255, 255, 0.04);
    }}
    .plan-feature-item:last-child {{
      border-bottom: none;
    }}
    .plan-feature-item strong {{
      color: #ffffff;
    }}
    .feat-icon {{
      font-size: 16px;
      line-height: 1;
      flex-shrink: 0;
      margin-top: 1px;
    }}

    /* CTA Buttons */
    .plan-cta-btn {{
      width: 100%;
      color: #ffffff;
      font-size: 15px;
      font-weight: 900;
      border: none;
      border-radius: 14px;
      padding: 14px 18px;
      cursor: pointer;
      display: flex;
      flex-direction: column;
      align-items: center;
      justify-content: center;
      gap: 3px;
      text-decoration: none;
      transition: transform 0.15s ease, filter 0.2s ease;
    }}
    .btn-pro {{
      background: linear-gradient(135deg, #dc2626 0%, #b91c1c 50%, #9333ea 100%);
      box-shadow: 0 8px 25px rgba(220, 38, 38, 0.4);
    }}
    .btn-plus {{
      background: linear-gradient(135deg, #059669 0%, #047857 50%, #0284c7 100%);
      box-shadow: 0 8px 25px rgba(5, 150, 105, 0.4);
    }}
    .plan-cta-btn:hover {{
      filter: brightness(1.1);
    }}
    .plan-cta-btn:active {{
      transform: scale(0.98);
    }}
    .btn-subtext {{
      font-size: 10.5px;
      font-weight: 600;
      opacity: 0.9;
    }}

    /* Warranties Row */
    .warranties-card {{
      background: rgba(15, 23, 42, 0.7);
      border: 1px solid rgba(255, 255, 255, 0.08);
      border-radius: 14px;
      padding: 12px;
      margin-bottom: 20px;
    }}
    .warranty-grid {{
      display: grid;
      grid-template-columns: repeat(3, 1fr);
      gap: 8px;
      text-align: center;
    }}
    .warranty-box {{
      background: rgba(255, 255, 255, 0.03);
      border: 1px solid rgba(255, 255, 255, 0.06);
      border-radius: 10px;
      padding: 8px 6px;
      font-size: 11px;
      font-weight: 700;
      color: #cbd5e1;
    }}
    .warranty-box span {{
      display: block;
      color: #60a5fa;
      font-size: 12px;
      margin-bottom: 3px;
    }}

    /* Step-by-Step Activation Section */
    .section-title {{
      font-size: 15px;
      font-weight: 800;
      margin: 22px 0 12px;
      color: #e2e8f0;
      display: flex;
      align-items: center;
      gap: 8px;
    }}
    .guide-tabs {{
      display: flex;
      gap: 8px;
      margin-bottom: 12px;
    }}
    .guide-tab-btn {{
      flex: 1;
      padding: 10px;
      border-radius: 12px;
      border: 1px solid rgba(255, 255, 255, 0.1);
      background: rgba(15, 23, 42, 0.6);
      color: #94a3b8;
      font-size: 12px;
      font-weight: 700;
      cursor: pointer;
      text-align: center;
      transition: all 0.2s ease;
    }}
    .guide-tab-btn.active {{
      background: rgba(59, 130, 246, 0.2);
      border-color: #3b82f6;
      color: #ffffff;
    }}
    .guide-panel {{
      display: none;
      background: rgba(15, 23, 42, 0.6);
      border: 1px solid rgba(255, 255, 255, 0.08);
      border-radius: 14px;
      padding: 14px;
      margin-bottom: 20px;
    }}
    .guide-panel.active {{
      display: block;
    }}
    .step-line {{
      display: flex;
      align-items: flex-start;
      gap: 10px;
      margin-bottom: 10px;
      font-size: 12px;
      color: #cbd5e1;
      line-height: 1.4;
    }}
    .step-line:last-child {{
      margin-bottom: 0;
    }}
    .step-num {{
      width: 22px;
      height: 22px;
      background: #3b82f6;
      color: #ffffff;
      font-weight: 900;
      font-size: 11px;
      border-radius: 50%;
      display: flex;
      align-items: center;
      justify-content: center;
      flex-shrink: 0;
      margin-top: 1px;
    }}

    /* Comparison Table */
    .comp-table {{
      width: 100%;
      border-collapse: collapse;
      margin: 12px 0 20px;
      background: rgba(15, 23, 42, 0.6);
      border-radius: 14px;
      overflow: hidden;
      border: 1px solid rgba(255,255,255,0.06);
      font-size: 11.5px;
    }}
    .comp-table th, .comp-table td {{
      padding: 10px 10px;
      text-align: left;
      border-bottom: 1px solid rgba(255,255,255,0.06);
    }}
    .comp-table th {{
      background: rgba(30, 41, 59, 0.85);
      color: #94a3b8;
      font-weight: 800;
      font-size: 11px;
      text-transform: uppercase;
    }}
    .comp-table .winner-pro {{
      color: #f87171;
      font-weight: 800;
      background: rgba(239, 68, 68, 0.06);
    }}
    .comp-table .winner-plus {{
      color: #34d399;
      font-weight: 800;
      background: rgba(16, 185, 129, 0.06);
    }}
    .comp-table .loser {{
      color: #94a3b8;
    }}

    /* Reviews */
    .reviews-card {{
      background: rgba(15, 23, 42, 0.6);
      border: 1px solid rgba(255,255,255,0.06);
      border-radius: 14px;
      padding: 12px;
      margin-bottom: 10px;
    }}
    .review-header {{
      display: flex;
      justify-content: space-between;
      margin-bottom: 4px;
      font-size: 12px;
    }}
    .reviewer {{
      font-weight: 700;
      color: #e2e8f0;
    }}
    .stars {{
      color: #fbbf24;
    }}
    .review-text {{
      font-size: 12px;
      color: var(--text-muted);
      line-height: 1.45;
    }}

    /* FAQ */
    .faq-item {{
      background: rgba(15, 23, 42, 0.6);
      border: 1px solid rgba(255,255,255,0.06);
      border-radius: 14px;
      margin-bottom: 8px;
      overflow: hidden;
    }}
    .faq-q {{
      padding: 12px 14px;
      font-size: 12.5px;
      font-weight: 700;
      cursor: pointer;
      display: flex;
      justify-content: space-between;
      align-items: center;
    }}
    .faq-a {{
      padding: 0 14px 12px;
      font-size: 12px;
      color: var(--text-muted);
      line-height: 1.45;
      display: none;
    }}
    .faq-item.active .faq-a {{
      display: block;
    }}
    .faq-item.active .faq-toggle {{
      transform: rotate(45deg);
    }}
    .faq-toggle {{
      font-size: 16px;
      color: #94a3b8;
      transition: transform 0.2s ease;
    }}

    /* Sticky Bottom Dual Bar on Mobile */
    .sticky-bar {{
      position: fixed;
      bottom: 0;
      left: 0;
      right: 0;
      background: rgba(7, 10, 18, 0.96);
      backdrop-filter: blur(16px);
      -webkit-backdrop-filter: blur(16px);
      border-top: 1px solid rgba(59, 130, 246, 0.35);
      padding: 10px 14px;
      z-index: 999;
      transform: translateY(120%);
      transition: transform 0.3s cubic-bezier(0.16, 1, 0.3, 1);
    }}
    .sticky-bar.visible {{
      transform: translateY(0);
    }}
    .sticky-content {{
      max-width: 580px;
      margin: 0 auto;
      display: flex;
      align-items: center;
      gap: 10px;
    }}
    .sticky-btn-wrap {{
      flex: 1;
      display: flex;
      flex-direction: column;
      align-items: center;
    }}
    .sticky-btn-sub {{
      font-size: 9.5px;
      color: #cbd5e1;
      margin-top: 2px;
    }}
    .sticky-half-btn {{
      width: 100%;
      border: none;
      border-radius: 12px;
      padding: 11px 12px;
      font-size: 12.5px;
      font-weight: 800;
      cursor: pointer;
      text-align: center;
      color: #ffffff;
    }}
    .sticky-pro {{
      background: linear-gradient(135deg, #dc2626 0%, #b91c1c 100%);
      box-shadow: 0 4px 15px rgba(220, 38, 38, 0.4);
    }}
    .sticky-plus {{
      background: linear-gradient(135deg, #059669 0%, #047857 100%);
      box-shadow: 0 4px 15px rgba(5, 150, 105, 0.4);
    }}

    /* Live Buyer Toast */
    .buyer-toast {{
      position: fixed;
      bottom: 84px;
      left: 14px;
      background: rgba(15, 23, 42, 0.95);
      border: 1px solid rgba(16, 185, 129, 0.4);
      border-radius: 12px;
      padding: 8px 12px;
      display: flex;
      align-items: center;
      gap: 8px;
      z-index: 998;
      box-shadow: 0 8px 20px rgba(0,0,0,0.5);
      opacity: 0;
      transform: translateY(15px);
      transition: opacity 0.4s ease, transform 0.4s ease;
      pointer-events: none;
      max-width: 310px;
    }}
    .buyer-toast.show {{
      opacity: 1;
      transform: translateY(0);
    }}
    .toast-dot {{
      width: 8px;
      height: 8px;
      border-radius: 50%;
      background: #34d399;
      box-shadow: 0 0 8px #34d399;
    }}
    .toast-text {{
      font-size: 11px;
      color: #e2e8f0;
      line-height: 1.3;
    }}
    .toast-time {{
      color: #94a3b8;
      font-size: 10px;
    }}

    .footer {{
      margin-top: 26px;
      text-align: center;
      font-size: 11px;
      color: #64748b;
      line-height: 1.6;
    }}
  </style>
</head>
<body>
  <div class="container">
    
    <!-- Verified Store Header -->
    <div class="brand-header">
      <div class="brand-logo-wrap">
        <span class="brand-crown">👑</span>
        <div class="brand-name">PRIME<span>HUB</span></div>
      </div>
      <div class="brand-verified">
        ✓ Verified Store
      </div>
    </div>

    <!-- Top Badge & Heading -->
    <div style="text-align: center;">
      <div class="badge">
        <span class="pulse-dot"></span>
        FLASH SALE LIVE &bull; LIMITED REDEEM CODES
      </div>
      <h1 class="title">GOOGLE GEMINI AI SUBSCRIPTIONS</h1>
      <p class="subtitle">
        Powerful Google AI at Unbeatable Prices &bull; Instant Delivery on Fresh Personal Gmail
      </p>
    </div>

    <!-- Hero Creative Banner Showcase -->
    <div class="hero-banner-card">
      <img src="/gemini-banner.jpg?v={cache_buster}" alt="Google Gemini AI at Unbeatable Prices - Prime Hub" class="hero-banner-img">
      <div class="poster-footer-bar">
        <span>✨ <span class="hl">100% Matching Ad Offer:</span> 2-Hour Hold Link Warranty &bull; 7-Day Warranty After Activation</span>
      </div>
    </div>

    <!-- Fresh Gmail Crucial Notice -->
    <div class="fresh-account-alert">
      <span class="alert-icon">⚠️</span>
      <div class="alert-text">
        <strong>Important Activation Requirement:</strong><br>
        All activation links work exclusively on a <strong>FRESH / CLEAN Google (Gmail) account</strong>. (Do not use an account with existing active Google One subscriptions or family group locks).
      </div>
    </div>

    <!-- Urgency & Scarcity Wrap -->
    <div class="urgency-wrap" id="mainUrgency">
      <div class="timer-bar">
        <span>🔥 Current Promo Batch Closes In:</span>
        <span class="countdown" id="timer">14:59</span>
      </div>
      <div class="stock-header">
        <span>Batch Status: <strong style="color: #60a5fa;">Selling Fast ⚡</strong></span>
        <span class="stock-highlight">🔥 Only <span id="dynamicStock">247</span> Codes Remaining</span>
      </div>
      <div class="stock-track">
        <div class="stock-fill" id="stockFillBar" style="width: 76%;"></div>
      </div>
    </div>

    <!-- Dual Plan Cards Section -->
    <div class="plan-section-title">
      <span>⚡ CHOOSE YOUR GEMINI PLAN</span>
    </div>

    <div class="plans-grid">

      <!-- PLAN 1: Gemini AI Pro 12 Months (₹599) -->
      <div class="plan-card pro-plan">
        <span class="card-top-tag tag-pro">👑 1 FULL YEAR PRO &bull; 5TB STORAGE</span>
        <div class="plan-header">
          <div>
            <div class="plan-title">Gemini AI Pro</div>
            <div class="plan-duration">12 Months Access on Fresh Gmail</div>
          </div>
          <div class="price-wrap">
            <div class="price-strike">₹23,999</div>
            <div class="price-bold price-pro">₹599</div>
          </div>
        </div>

        <div class="requirement-callout callout-pro">
          <span>💳</span>
          <span>Requires any valid Visa/Mastercard debit or credit card, or virtual card</span>
        </div>

        <ul class="plan-features">
          <li class="plan-feature-item">
            <span class="feat-icon">☁️</span>
            <div><strong>5 TB Google Cloud Storage</strong> (Drive + Gmail + Photos)</div>
          </li>
          <li class="plan-feature-item">
            <span class="feat-icon">▶️</span>
            <div><strong>1,000 Google Flow Credits</strong> refreshed every month</div>
          </li>
          <li class="plan-feature-item">
            <span class="feat-icon">🅰️</span>
            <div><strong>Antigravity AI Access</strong> (3.8 Flash High Model)</div>
          </li>
          <li class="plan-feature-item">
            <span class="feat-icon">👥</span>
            <div><strong>Add up to 5 Family Members</strong> at no extra cost</div>
          </li>
          <li class="plan-feature-item">
            <span class="feat-icon">🔑</span>
            <div><strong>CDK Key & USA VPN</strong> activation guide included</div>
          </li>
          <li class="plan-feature-item">
            <span class="feat-icon">⏱️</span>
            <div><strong>Redeem within 6 hours</strong> of purchase</div>
          </li>
          <li class="plan-feature-item">
            <span class="feat-icon">🛡️</span>
            <div><strong>2-Hour Hold Link Warranty</strong> + 7-Day Warranty after activation</div>
          </li>
        </ul>

        <button class="plan-cta-btn btn-pro" onclick="openPlan(event, '12m')">
          👉 Claim 12 Months Pro for ₹599
          <span class="btn-subtext">Instant CDK Delivery via @PrimeHubUs_Bot</span>
        </button>
      </div>

      <!-- PLAN 2: Gemini AI Plus 6 Months (₹249) -->
      <div class="plan-card plus-plan">
        <span class="card-top-tag tag-plus">⚡ NO CARD NEEDED &bull; INSTANT REDEEM</span>
        <div class="plan-header">
          <div>
            <div class="plan-title">Gemini AI Plus</div>
            <div class="plan-duration">6 Months Access on Fresh Gmail</div>
          </div>
          <div class="price-wrap">
            <div class="price-strike">₹11,999</div>
            <div class="price-bold price-plus">₹249</div>
          </div>
        </div>

        <div class="requirement-callout callout-plus">
          <span>✅</span>
          <span>Zero Card Required &bull; 1-Click Single Activation Link</span>
        </div>

        <ul class="plan-features">
          <li class="plan-feature-item">
            <span class="feat-icon">🧠</span>
            <div><strong>Access to Gemini Advanced AI Models</strong> (3.1 Pro, 3.5 Flash & 3.6 Flash)</div>
          </li>
          <li class="plan-feature-item">
            <span class="feat-icon">💾</span>
            <div><strong>400 GB Google Cloud Storage</strong></div>
          </li>
          <li class="plan-feature-item">
            <span class="feat-icon">🌊</span>
            <div><strong>250 Google Flow Credits</strong></div>
          </li>
          <li class="plan-feature-item">
            <span class="feat-icon">👥</span>
            <div><strong>Add up to 5 Family Members</strong></div>
          </li>
          <li class="plan-feature-item">
            <span class="feat-icon">⚡</span>
            <div><strong>1-Click Redeem Link</strong> &mdash; No Card, No VPN Needed!</div>
          </li>
          <li class="plan-feature-item">
            <span class="feat-icon">🛡️</span>
            <div><strong>2-Hour Hold Link Warranty</strong> + 7-Day Warranty after activation</div>
          </li>
        </ul>

        <button class="plan-cta-btn btn-plus" onclick="openPlan(event, '6m')">
          👉 Claim 6 Months Plus for ₹249
          <span class="btn-subtext">No Card Needed &bull; Instant 1-Click Activation</span>
        </button>
      </div>

    </div>

    <!-- Warranties & Delivery Box -->
    <div class="warranties-card">
      <div class="warranty-grid">
        <div class="warranty-box">
          <span>🔒 2-Hour</span>
          Hold Link Warranty
        </div>
        <div class="warranty-box">
          <span>📅 7 Days</span>
          Warranty After Setup
        </div>
        <div class="warranty-box">
          <span>⚡ 60s</span>
          Instant Bot Delivery
        </div>
      </div>
    </div>

    <!-- Step-by-Step Activation Guide Section -->
    <div class="section-title">📖 Step-by-Step Activation Guide</div>
    <div class="guide-tabs">
      <div class="guide-tab-btn active" id="tabBtn6m" onclick="switchGuide('6m')">
        Gemini 6M (No Card)
      </div>
      <div class="guide-tab-btn" id="tabBtn12m" onclick="switchGuide('12m')">
        Gemini 12M Pro (CDK)
      </div>
    </div>

    <!-- Panel 6M -->
    <div class="guide-panel active" id="panel6m">
      <div class="step-line">
        <span class="step-num">1</span>
        <span>Tap <strong>Claim 6 Months (₹249)</strong> to open @PrimeHubUs_Bot on Telegram and pay via UPI or Crypto.</span>
      </div>
      <div class="step-line">
        <span class="step-num">2</span>
        <span>Receive your official Google Single-Click Redeem Link instantly.</span>
      </div>
      <div class="step-line">
        <span class="step-num">3</span>
        <span>Open Chrome on phone or PC logged into your <strong>fresh Google (Gmail) account</strong>.</span>
      </div>
      <div class="step-line">
        <span class="step-num">4</span>
        <span>Paste the link into Chrome and click <strong>"Activate Plan"</strong> &mdash; Done in 10 seconds (Zero card needed)!</span>
      </div>
    </div>

    <!-- Panel 12M Pro -->
    <div class="guide-panel" id="panel12m">
      <div class="step-line">
        <span class="step-num">1</span>
        <span>Tap <strong>Claim 12 Months (₹599)</strong> on Telegram and get your CDK Access Key from the bot.</span>
      </div>
      <div class="step-line">
        <span class="step-num">2</span>
        <span>Connect to any <strong>USA VPN</strong> (e.g. ProtonVPN or Urban VPN) on your browser.</span>
      </div>
      <div class="step-line">
        <span class="step-num">3</span>
        <span>Open <code>gemini.google/students/</code>, sign into your <strong>fresh Gmail</strong>, and click "Claim Student Offer".</span>
      </div>
      <div class="step-line">
        <span class="step-num">4</span>
        <span>Copy the full <strong>SheerID verification URL</strong> from your browser's address bar.</span>
      </div>
      <div class="step-line">
        <span class="step-num">5</span>
        <span>Go to <code>geminipass.si</code>, paste your CDK Key & SheerID URL, and click <strong>"Start Verification"</strong>.</span>
      </div>
      <div class="step-line">
        <span class="step-num">6</span>
        <span>Once approved, click "Open Student Offer Claim Link".</span>
      </div>
      <div class="step-line">
        <span class="step-num">7</span>
        <span>Add any valid Visa/Mastercard debit or credit card, or virtual card, and confirm your subscription &mdash; Done!</span>
      </div>
    </div>

    <!-- Comparison Table -->
    <div class="section-title">📊 Plan Comparison</div>
    <table class="comp-table">
      <thead>
        <tr>
          <th>Feature</th>
          <th>Official Google</th>
          <th>Gemini Plus (6M)</th>
          <th>Gemini Pro (12M)</th>
        </tr>
      </thead>
      <tbody>
        <tr>
          <td><strong>Price</strong></td>
          <td class="loser">₹23,999/yr</td>
          <td class="winner-plus">₹249 (6 Months)</td>
          <td class="winner-pro">₹599 (1 Year)</td>
        </tr>
        <tr>
          <td><strong>Card Requirement</strong></td>
          <td class="loser">Required</td>
          <td class="winner-plus">❌ NO CARD NEEDED</td>
          <td class="winner-pro">Any Visa/Mastercard/Virtual</td>
        </tr>
        <tr>
          <td><strong>Storage</strong></td>
          <td class="loser">2 TB</td>
          <td class="winner-plus">400 GB Storage</td>
          <td class="winner-pro">5 TB Cloud Storage</td>
        </tr>
        <tr>
          <td><strong>AI Models</strong></td>
          <td class="loser">Standard</td>
          <td class="winner-plus">Gemini 3.1, 3.5, 3.6</td>
          <td class="winner-pro">Gemini Advanced + Antigravity</td>
        </tr>
        <tr>
          <td><strong>Flow Credits</strong></td>
          <td class="loser">Limited</td>
          <td class="winner-plus">250 / Month</td>
          <td class="winner-pro">1,000 / Month</td>
        </tr>
        <tr>
          <td><strong>Family Slots</strong></td>
          <td class="loser">Individual</td>
          <td class="winner-plus">Add up to 5 Members</td>
          <td class="winner-pro">Add up to 5 Members</td>
        </tr>
        <tr>
          <td><strong>Warranty</strong></td>
          <td class="loser">Standard</td>
          <td class="winner-plus">7-Day Warranty</td>
          <td class="winner-pro">7-Day Warranty</td>
        </tr>
      </tbody>
    </table>

    <!-- Verified Customer Reviews -->
    <div class="section-title">💬 Customer Reviews</div>
    
    <div class="reviews-card">
      <div class="review-header">
        <span class="reviewer">Vikas M. &bull; Developer (Bangalore)</span>
        <span class="stars">★★★★★</span>
      </div>
      <p class="review-text">
        "Took the 12-month Pro plan for ₹599. Connected to USA VPN, pasted the CDK key on geminipass, added my virtual debit card and activated 5TB Google Drive in under 5 minutes. Best ₹599 deal ever."
      </p>
    </div>

    <div class="reviews-card">
      <div class="review-header">
        <span class="reviewer">Pooja K. &bull; Content Creator (Delhi)</span>
        <span class="stars">★★★★★</span>
      </div>
      <p class="review-text">
        "I didn't want to use any card, so the ₹249 6-Month plan with zero card requirement was a lifesaver. Clicked the bot link, activated in Chrome on my fresh Gmail in 10 seconds!"
      </p>
    </div>

    <div class="reviews-card">
      <div class="review-header">
        <span class="reviewer">Aditya R. &bull; Engineering Student (Pune)</span>
        <span class="stars">★★★★★</span>
      </div>
      <p class="review-text">
        "Gemini 3.5 Flash and 1,000 Flow credits are amazing. Delivery from @PrimeHubUs_Bot was automatic within 30 seconds."
      </p>
    </div>

    <!-- FAQ Accordion -->
    <div class="section-title">❓ Frequently Asked Questions</div>

    <div class="faq-item" onclick="toggleFaq(this)">
      <div class="faq-q">
        <span>Why is a fresh Google (Gmail) account required?</span>
        <span class="faq-toggle">+</span>
      </div>
      <div class="faq-a">
        Google promotional offers cannot stack on email accounts that already have an ongoing active Google One subscription or family group locks. Creating a fresh, clean Gmail account ensures 100% instant successful activation with zero errors.
      </div>
    </div>

    <div class="faq-item" onclick="toggleFaq(this)">
      <div class="faq-q">
        <span>What card is required for the 12-Month Pro plan?</span>
        <span class="faq-toggle">+</span>
      </div>
      <div class="faq-a">
        The 12-Month plan requires any valid Visa or Mastercard debit or credit card, or virtual card. Google uses this to set up your subscription verification. (If you don't have a card, choose our 6-Month Plan which requires NO card at all!).
      </div>
    </div>

    <div class="faq-item" onclick="toggleFaq(this)">
      <div class="faq-q">
        <span>Does the 6-Month Plus plan need any card or VPN?</span>
        <span class="faq-toggle">+</span>
      </div>
      <div class="faq-a">
        No! The 6-Month plan is a single-click redeem link. You do NOT need any credit/debit card, and you do NOT need any VPN.
      </div>
    </div>

    <div class="faq-item" onclick="toggleFaq(this)">
      <div class="faq-q">
        <span>What is your warranty policy?</span>
        <span class="faq-toggle">+</span>
      </div>
      <div class="faq-a">
        We provide a 2-Hour Hold Link Warranty (guaranteeing your link is 100% fresh and unredeemed upon delivery) plus a 7-Day Warranty After Activation with dedicated Telegram support.
      </div>
    </div>

    <div class="faq-item" onclick="toggleFaq(this)">
      <div class="faq-q">
        <span>Which payment methods are accepted?</span>
        <span class="faq-toggle">+</span>
      </div>
      <div class="faq-a">
        Our bot supports instant auto-verification for UPI (PhonePe, Google Pay, Paytm, BHIM, QR scan), Binance Pay, USDT (BEP20 / TRC20), and Store Wallet balance.
      </div>
    </div>

    <!-- Footer -->
    <div class="footer">
      <p>&copy; {settings.STORE_NAME}. All rights reserved.</p>
      <p>Official automated delivery powered by Team Prime Hub on Telegram.</p>
    </div>

  </div>

  <!-- Sticky Bottom Dual Bar on Mobile -->
  <div class="sticky-bar" id="stickyBar">
    <div class="sticky-content">
      <div class="sticky-btn-wrap">
        <button class="sticky-half-btn sticky-plus" onclick="openPlan(event, '6m')">
          6M Plus &bull; ₹249
        </button>
        <span class="sticky-btn-sub">No Card Needed</span>
      </div>
      <div class="sticky-btn-wrap">
        <button class="sticky-half-btn sticky-pro" onclick="openPlan(event, '12m')">
          12M Pro &bull; ₹599
        </button>
        <span class="sticky-btn-sub">5TB Storage + CDK</span>
      </div>
    </div>
  </div>

  <!-- Live Buyer Notification Toast -->
  <div class="buyer-toast" id="buyerToast">
    <div class="toast-dot"></div>
    <div class="toast-text">
      <strong id="toastName">Rahul S. from Bangalore</strong><br>
      <span>Activated Gemini Pro 12M &bull; <span class="toast-time" id="toastTime">2m ago</span></span>
    </div>
  </div>

  <script>
    // 15-minute countdown urgency timer
    let minutes = 14;
    let seconds = 59;
    setInterval(function() {{
      if (seconds === 0) {{
        if (minutes === 0) {{
          minutes = 14;
          seconds = 59;
        }} else {{
          minutes--;
          seconds = 59;
        }}
      }} else {{
        seconds--;
      }}
      const minStr = String(minutes).padStart(2, '0');
      const secStr = String(seconds).padStart(2, '0');
      const el = document.getElementById('timer');
      if (el) el.textContent = minStr + ':' + secStr;
    }}, 1000);

    // Dynamic random stock counter: always 150+ codes remaining (e.g. 175 to 295)
    (function() {{
      const minCodes = 175;
      const maxCodes = 295;
      const randomCodes = Math.floor(Math.random() * (maxCodes - minCodes + 1)) + minCodes;
      const stockEl = document.getElementById('dynamicStock');
      const barEl = document.getElementById('stockFillBar');
      if (stockEl) stockEl.textContent = randomCodes;
      if (barEl) {{
        const pct = Math.min(88, Math.max(50, Math.round(((500 - randomCodes) / 500) * 100)));
        barEl.style.width = pct + '%';
      }}
    }})();

    // Guide Tab Switching
    function switchGuide(type) {{
      const btn6m = document.getElementById('tabBtn6m');
      const btn12m = document.getElementById('tabBtn12m');
      const p6m = document.getElementById('panel6m');
      const p12m = document.getElementById('panel12m');
      if (type === '6m') {{
        btn6m.classList.add('active');
        btn12m.classList.remove('active');
        p6m.classList.add('active');
        p12m.classList.remove('active');
      }} else {{
        btn12m.classList.add('active');
        btn6m.classList.remove('active');
        p12m.classList.add('active');
        p6m.classList.remove('active');
      }}
    }}

    // FAQ Accordion toggle
    function toggleFaq(el) {{
      el.classList.toggle('active');
    }}

    // Sticky Bottom Bar scroll listener
    const stickyBar = document.getElementById('stickyBar');
    const mainUrgency = document.getElementById('mainUrgency');
    window.addEventListener('scroll', function() {{
      if (mainUrgency) {{
        const rect = mainUrgency.getBoundingClientRect();
        if (rect.bottom < 50) {{
          stickyBar.classList.add('visible');
        }} else {{
          stickyBar.classList.remove('visible');
        }}
      }}
    }});

    // Live Social Proof Notification Popups
    const buyers = [
      {{ name: "Rahul S. from Bangalore", plan: "Gemini Pro 12M", time: "2m ago" }},
      {{ name: "Priya M. from Mumbai", plan: "Gemini Plus 6M", time: "4m ago" }},
      {{ name: "Vikram R. from Delhi NCR", plan: "Gemini Pro 12M", time: "6m ago" }},
      {{ name: "Ananya K. from Hyderabad", plan: "Gemini Plus 6M", time: "8m ago" }},
      {{ name: "Sameer T. from Pune", plan: "Gemini Pro 12M", time: "11m ago" }},
      {{ name: "Aditya P. from Chennai", plan: "Gemini Plus 6M", time: "14m ago" }},
      {{ name: "Kavita D. from Kolkata", plan: "Gemini Pro 12M", time: "17m ago" }}
    ];
    let toastIndex = 0;
    const toast = document.getElementById('buyerToast');
    const toastName = document.getElementById('toastName');
    const toastTime = document.getElementById('toastTime');

    function showNextToast() {{
      if (!toast) return;
      const b = buyers[toastIndex % buyers.length];
      toastName.innerHTML = b.name + "<br><span>Activated " + b.plan + " &bull; <span class='toast-time'>" + b.time + "</span></span>";
      toast.classList.add('show');

      setTimeout(function() {{
        toast.classList.remove('show');
      }}, 4000);

      toastIndex++;
    }}
    setTimeout(function() {{
      showNextToast();
      setInterval(showNextToast, 9000);
    }}, 2500);

    // Plan Redirect Handler with Meta Pixel Tracking
    function openPlan(e, planType) {{
      if (e && e.preventDefault) e.preventDefault();

      const is12m = planType === '12m';
      const planName = is12m ? 'Gemini AI Pro 12 Months (5TB)' : 'Gemini AI Plus 6 Months (No Card)';
      const planPrice = is12m ? 599.00 : 249.00;
      const deepLink = is12m ? "{deep_link_12m}" : "{deep_link_6m}";
      const webFallback = is12m ? "{web_fallback_12m}" : "{web_fallback_6m}";

      try {{
        if (typeof fbq === 'function') {{
          fbq('track', 'Lead', {{
            content_name: planName,
            content_category: 'AI Subscription',
            value: planPrice,
            currency: 'INR'
          }});
          fbq('track', 'InitiateCheckout', {{
            content_name: planName,
            value: planPrice,
            currency: 'INR'
          }});
        }}
      }} catch(err) {{
        console.warn('Pixel track error', err);
      }}

      let fallbackTimer = setTimeout(function() {{
        window.location.href = webFallback;
      }}, 500);

      window.addEventListener('blur', function() {{
        clearTimeout(fallbackTimer);
      }});

      window.location.href = deepLink;
    }}
  </script>
</body>
</html>
"""


def _build_pixel_snippet(effective_pixel: str, content_name: str, category: str, value: float) -> str:
    if effective_pixel:
        esc_pixel = html.escape(effective_pixel)
        return f"""
    <!-- Meta Pixel Code -->
    <script>
    !function(f,b,e,v,n,t,s)
    {{if(f.fbq)return;n=f.fbq=function(){{n.callMethod?
    n.callMethod.apply(n,arguments):n.queue.push(arguments)}};
    if(!f._fbq)f._fbq=n;n.push=n;n.loaded=!0;n.version='2.0';
    n.queue=[];t=b.createElement(e);t.async=!0;
    t.src=v;s=b.getElementsByTagName(e)[0];
    s.parentNode.insertBefore(t,s)}}(window, document,'script',
    'https://connect.facebook.net/en_US/fbevents.js');
    fbq('init', '{esc_pixel}');
    fbq('track', 'PageView');
    fbq('track', 'ViewContent', {{
      content_name: '{html.escape(content_name)}',
      content_category: '{html.escape(category)}',
      value: {value:.2f},
      currency: 'INR'
    }});
    </script>
    <noscript><img height="1" width="1" style="display:none"
    src="https://www.facebook.com/tr?id={esc_pixel}&ev=PageView&noscript=1"
    /></noscript>
    <!-- End Meta Pixel Code -->
        """
    return """
    <script>
    window.fbq = function() { console.log('[Meta Pixel]', arguments); };
    </script>
    """


def render_coursera_bridge_html(
    bot_username: str,
    utm_source: str = "meta",
    utm_campaign: str = "coursera",
    pixel_id: str | None = None,
    whatsapp_number: str | None = None,
) -> str:
    effective_bot = bot_username or settings.TELEGRAM_BOT_USERNAME or "PrimeHubUs_Bot"
    effective_pixel = pixel_id or settings.META_PIXEL_ID or "2035067993878515"
    raw_wa = whatsapp_number or getattr(settings, "WHATSAPP_NUMBER", "") or "919867040500"
    wa_digits = re.sub(r"\D", "", raw_wa) or "919867040500"
    esc_bot = html.escape(effective_bot)

    deep_coursera = f"tg://resolve?domain={esc_bot}&start=meta_coursera_650"
    web_coursera = f"https://t.me/{esc_bot}?start=meta_coursera_650"

    deep_edx = f"tg://resolve?domain={esc_bot}&start=meta_edx_450"
    web_edx = f"https://t.me/{esc_bot}?start=meta_edx_450"

    deep_shop = f"tg://resolve?domain={esc_bot}&start=shop"
    web_shop = f"https://t.me/{esc_bot}?start=shop"

    wa_coursera = (
        f"https://wa.me/{wa_digits}?text="
        + quote("Hi PrimeHub! I want to buy Coursera Premium 12 Months (Org+) for Rs 650. Please share payment details.")
    )
    wa_edx = (
        f"https://wa.me/{wa_digits}?text="
        + quote("Hi PrimeHub! I want to buy edX Premium Org+ 12 Months for Rs 450. Please share payment details.")
    )
    wa_tools = (
        f"https://wa.me/{wa_digits}?text="
        + quote("Hi PrimeHub! I visited your Coursera page and want to check other digital tools & subscriptions available.")
    )

    pixel_code = _build_pixel_snippet(
        effective_pixel,
        content_name="Coursera Premium 12 Months & edX Premium Org+ 12 Months",
        category="Online Learning & Certifications",
        value=650.00,
    )

    template = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
  <title>Coursera Premium 12 Months (Rs 650) & edX Premium Org+ 12 Months (Rs 450) — PrimeHub</title>
  <meta name="description" content="Get Coursera Premium 12 Months (Org+) for Rs 650 or edX Premium Org+ 12 Months for Rs 450. Ready private account with dedicated email & password, certificates on your name, and 1 month warranty.">
  <meta property="og:title" content="Coursera Premium 12 Months — Rs 650 | edX Premium Org+ 12M — Rs 450">
  <meta property="og:description" content="Private ready-to-use account with dedicated email & password, certificates on your name, and 1 month warranty. Explore AI, Design & Productivity tools inside PrimeHub Store.">
  <meta property="og:image" content="https://primehubbotv3clean-production.up.railway.app/coursera-banner.jpg?v=3">
  <meta property="og:type" content="product">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:image" content="https://primehubbotv3clean-production.up.railway.app/coursera-banner.jpg?v=3">
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800;900&display=swap" rel="stylesheet">
  __PIXEL_CODE__
  <style>
    :root {
      --bg: #040814;
      --surface: rgba(13, 21, 38, 0.92);
      --border: rgba(56, 189, 248, 0.24);
      --coursera-blue: #0056d2;
      --coursera-glow: #38bdf8;
      --edx-rose: #d946ef;
      --gold: #facc15;
      --green: #10b981;
      --text: #f8fafc;
      --muted: #94a3b8;
    }
    * {
      box-sizing: border-box;
      margin: 0;
      padding: 0;
      font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif;
      -webkit-tap-highlight-color: transparent;
    }
    body {
      background: radial-gradient(circle at 50% 0%, #0f295c 0%, #070d1d 48%, #03060f 100%);
      color: var(--text);
      min-height: 100vh;
      display: flex;
      flex-direction: column;
      align-items: center;
      padding: 12px 12px 115px;
      overflow-x: hidden;
    }
    .container {
      max-width: 620px;
      width: 100%;
      margin: 0 auto;
    }

    /* Top Header */
    .brand-header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      margin-bottom: 10px;
      padding: 4px 2px;
    }
    .brand-logo {
      display: flex;
      align-items: center;
      gap: 8px;
      font-weight: 800;
      font-size: 16px;
      letter-spacing: -0.02em;
      color: #fff;
    }
    .brand-crown {
      background: linear-gradient(135deg, #facc15, #f59e0b);
      color: #090d16;
      width: 26px;
      height: 26px;
      border-radius: 7px;
      display: flex;
      align-items: center;
      justify-content: center;
      font-size: 14px;
    }
    .live-pill {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      background: rgba(16, 185, 129, 0.14);
      border: 1px solid rgba(16, 185, 129, 0.45);
      color: #6ee7b7;
      padding: 5px 10px;
      border-radius: 99px;
      font-size: 11px;
      font-weight: 800;
      letter-spacing: 0.04em;
    }
    .pulse-dot {
      width: 7px;
      height: 7px;
      border-radius: 50%;
      background: #10b981;
      box-shadow: 0 0 8px #10b981;
      animation: pulse 1.6s infinite;
    }
    @keyframes pulse {
      0% { transform: scale(0.95); opacity: 0.85; }
      50% { transform: scale(1.3); opacity: 1; }
      100% { transform: scale(0.95); opacity: 0.85; }
    }

    /* Banner */
    .hero-banner {
      width: 100%;
      border-radius: 16px;
      overflow: hidden;
      border: 1.5px solid rgba(56, 189, 248, 0.35);
      box-shadow: 0 18px 40px -12px rgba(0, 86, 210, 0.5);
      margin-bottom: 14px;
      background: #0a1124;
    }
    .hero-banner img {
      width: 100%;
      height: auto;
      display: block;
    }

    /* Urgency Strip */
    .urgency-bar {
      background: linear-gradient(90deg, rgba(0, 86, 210, 0.28), rgba(16, 185, 129, 0.16));
      border: 1px solid rgba(56, 189, 248, 0.35);
      border-radius: 12px;
      padding: 9px 12px;
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
      margin-bottom: 16px;
      font-size: 12.5px;
      font-weight: 700;
    }
    .urgency-left {
      display: flex;
      align-items: center;
      gap: 7px;
      color: #e0f2fe;
    }
    .stock-badge {
      background: rgba(16, 185, 129, 0.18);
      border: 1px solid rgba(16, 185, 129, 0.45);
      color: #6ee7b7;
      padding: 2px 7px;
      border-radius: 6px;
      font-weight: 900;
    }
    .timer-btn {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      background: linear-gradient(135deg, rgba(245, 158, 11, 0.25), rgba(239, 68, 68, 0.28));
      border: 1px solid rgba(250, 204, 21, 0.68);
      color: #fde047;
      padding: 6px 11px;
      border-radius: 99px;
      font-size: 12px;
      font-weight: 900;
      cursor: pointer;
      white-space: nowrap;
      box-shadow: 0 0 14px rgba(245, 158, 11, 0.22);
      transition: transform 0.15s ease;
    }
    .timer-btn:active {
      transform: scale(0.96);
    }
    .timer-digits {
      font-variant-numeric: tabular-nums;
      color: #ffffff;
      background: rgba(0, 0, 0, 0.35);
      padding: 2px 6px;
      border-radius: 5px;
    }

    /* Section Titles */
    .section-head {
      text-align: center;
      margin-bottom: 14px;
    }
    .section-head h1 {
      font-size: 22px;
      font-weight: 900;
      line-height: 1.25;
      margin-bottom: 6px;
      background: linear-gradient(to right, #ffffff, #bae6fd);
      -webkit-background-clip: text;
      -webkit-text-fill-color: transparent;
    }
    .section-head p {
      font-size: 13px;
      color: var(--muted);
      line-height: 1.45;
    }

    /* Plan Cards */
    .plan-card {
      background: var(--surface);
      border: 1.5px solid var(--border);
      border-radius: 18px;
      padding: 18px 16px;
      margin-bottom: 16px;
      position: relative;
      overflow: hidden;
      box-shadow: 0 12px 30px -14px rgba(0, 0, 0, 0.7);
    }
    .plan-card.coursera-card {
      border-color: rgba(56, 189, 248, 0.55);
      background: linear-gradient(160deg, rgba(0, 86, 210, 0.22) 0%, rgba(11, 18, 36, 0.96) 55%);
    }
    .plan-card.edx-card {
      border-color: rgba(217, 70, 239, 0.42);
      background: linear-gradient(160deg, rgba(162, 28, 175, 0.16) 0%, rgba(11, 18, 36, 0.96) 55%);
    }
    .plan-top-badge {
      display: inline-block;
      font-size: 10.5px;
      font-weight: 900;
      letter-spacing: 0.06em;
      text-transform: uppercase;
      padding: 4px 10px;
      border-radius: 99px;
      margin-bottom: 10px;
    }
    .badge-coursera {
      background: linear-gradient(90deg, #facc15, #f59e0b);
      color: #090d16;
    }
    .badge-edx {
      background: rgba(217, 70, 239, 0.18);
      border: 1px solid rgba(232, 121, 249, 0.45);
      color: #f5d0fe;
    }

    .plan-header {
      display: flex;
      justify-content: space-between;
      align-items: flex-start;
      gap: 12px;
      margin-bottom: 12px;
    }
    .plan-title {
      font-size: 19px;
      font-weight: 900;
      color: #fff;
      line-height: 1.25;
    }
    .plan-sub {
      font-size: 12.5px;
      color: #cbd5e1;
      margin-top: 4px;
      line-height: 1.4;
    }
    .price-box {
      text-align: right;
      flex-shrink: 0;
    }
    .price-old {
      font-size: 12px;
      color: #94a3b8;
      text-decoration: line-through;
      font-weight: 600;
    }
    .price-now {
      font-size: 26px;
      font-weight: 900;
      color: var(--gold);
      line-height: 1.05;
    }
    .price-period {
      font-size: 11px;
      color: #7dd3fc;
      font-weight: 700;
    }

    .uni-strip {
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
      margin-bottom: 14px;
    }
    .uni-chip {
      background: rgba(255, 255, 255, 0.06);
      border: 1px solid rgba(255, 255, 255, 0.12);
      padding: 4px 8px;
      border-radius: 6px;
      font-size: 11px;
      font-weight: 700;
      color: #e2e8f0;
    }

    .spec-box {
      background: rgba(2, 6, 23, 0.52);
      border: 1px solid rgba(148, 163, 184, 0.18);
      border-radius: 12px;
      padding: 12px 13px;
      margin-bottom: 14px;
    }
    .spec-heading {
      font-size: 12px;
      font-weight: 800;
      text-transform: uppercase;
      letter-spacing: 0.05em;
      color: #7dd3fc;
      margin-bottom: 8px;
    }
    .edx-card .spec-heading {
      color: #f0abfc;
    }
    .spec-desc {
      font-size: 12.5px;
      color: #e2e8f0;
      line-height: 1.5;
      margin-bottom: 10px;
    }
    .feature-list {
      list-style: none;
      display: grid;
      gap: 7px;
    }
    .feature-list li {
      display: flex;
      align-items: flex-start;
      gap: 8px;
      font-size: 13px;
      color: #f1f5f9;
      line-height: 1.4;
    }
    .chk {
      color: #10b981;
      font-weight: 900;
      flex-shrink: 0;
    }

    .access-note {
      background: rgba(16, 185, 129, 0.1);
      border: 1px dashed rgba(16, 185, 129, 0.45);
      border-radius: 10px;
      padding: 9px 12px;
      font-size: 12px;
      color: #a7f3d0;
      line-height: 1.45;
      margin-bottom: 14px;
    }

    /* CTA Buttons */
    .cta-btn {
      width: 100%;
      border: none;
      border-radius: 12px;
      padding: 14px 16px;
      font-size: 15px;
      font-weight: 900;
      color: #fff;
      cursor: pointer;
      display: flex;
      align-items: center;
      justify-content: center;
      gap: 8px;
      text-decoration: none;
      transition: transform 0.15s ease, box-shadow 0.15s ease;
    }
    .cta-btn:active {
      transform: scale(0.98);
    }
    .cta-coursera {
      background: linear-gradient(135deg, #0056d2 0%, #2563eb 55%, #0284c7 100%);
      box-shadow: 0 10px 24px -6px rgba(37, 99, 235, 0.65);
      border: 1px solid rgba(125, 211, 252, 0.45);
    }
    .cta-edx {
      background: linear-gradient(135deg, #9333ea 0%, #c026d3 100%);
      box-shadow: 0 10px 24px -6px rgba(192, 38, 211, 0.5);
      border: 1px solid rgba(240, 171, 252, 0.4);
    }
    .cta-whatsapp {
      margin-top: 9px;
      background: linear-gradient(135deg, #15803d 0%, #16a34a 55%, #22c55e 100%);
      box-shadow: 0 8px 20px -6px rgba(22, 163, 74, 0.55);
      border: 1px solid rgba(134, 239, 172, 0.45);
      font-size: 14px;
      padding: 12px 14px;
    }
    .cta-subline {
      text-align: center;
      font-size: 11.5px;
      color: var(--muted);
      margin-top: 8px;
      font-weight: 600;
    }

    /* Curiosity Discovery Showcase */
    .discovery-box {
      background: linear-gradient(165deg, rgba(30, 41, 59, 0.72), rgba(10, 15, 30, 0.95));
      border: 1.5px solid rgba(250, 204, 21, 0.35);
      border-radius: 18px;
      padding: 18px 15px;
      margin: 18px 0;
    }
    .discovery-title {
      font-size: 17px;
      font-weight: 900;
      color: #fff;
      margin-bottom: 4px;
      display: flex;
      align-items: center;
      gap: 8px;
    }
    .discovery-sub {
      font-size: 12.5px;
      color: #cbd5e1;
      line-height: 1.45;
      margin-bottom: 14px;
    }
    .cat-block {
      margin-bottom: 12px;
    }
    .cat-label {
      font-size: 11.5px;
      font-weight: 800;
      text-transform: uppercase;
      letter-spacing: 0.05em;
      color: var(--gold);
      margin-bottom: 7px;
    }
    .tool-pills {
      display: flex;
      flex-wrap: wrap;
      gap: 7px;
    }
    .tool-pill {
      display: inline-flex;
      align-items: center;
      gap: 5px;
      background: rgba(15, 23, 42, 0.9);
      border: 1px solid rgba(148, 163, 184, 0.28);
      color: #f8fafc;
      padding: 7px 10px;
      border-radius: 9px;
      font-size: 12px;
      font-weight: 700;
      text-decoration: none;
      transition: all 0.15s ease;
    }
    .tool-pill:hover {
      border-color: var(--coursera-glow);
      background: rgba(0, 86, 210, 0.24);
      transform: translateY(-1px);
    }
    .tool-pill .arrow {
      color: var(--coursera-glow);
      font-size: 11px;
    }
    .cta-store {
      margin-top: 10px;
      background: linear-gradient(135deg, #f59e0b, #eab308);
      color: #090d16;
      box-shadow: 0 8px 20px -6px rgba(245, 158, 11, 0.55);
    }

    /* Steps Section */
    .steps-card {
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 16px;
      padding: 16px;
      margin-bottom: 16px;
    }
    .steps-title {
      font-size: 16px;
      font-weight: 900;
      margin-bottom: 12px;
      color: #fff;
    }
    .step-row {
      display: flex;
      gap: 11px;
      margin-bottom: 11px;
    }
    .step-row:last-child {
      margin-bottom: 0;
    }
    .step-num {
      width: 26px;
      height: 26px;
      border-radius: 8px;
      background: rgba(56, 189, 248, 0.18);
      border: 1px solid rgba(56, 189, 248, 0.45);
      color: #7dd3fc;
      font-size: 13px;
      font-weight: 900;
      display: flex;
      align-items: center;
      justify-content: center;
      flex-shrink: 0;
    }
    .step-text strong {
      display: block;
      font-size: 13.5px;
      color: #fff;
      margin-bottom: 2px;
    }
    .step-text span {
      font-size: 12px;
      color: var(--muted);
      line-height: 1.4;
    }

    /* Reviews */
    .reviews-grid {
      display: grid;
      gap: 10px;
      margin-bottom: 18px;
    }
    .review-card {
      background: rgba(15, 23, 42, 0.72);
      border: 1px solid rgba(148, 163, 184, 0.18);
      border-radius: 14px;
      padding: 12px 14px;
    }
    .review-top {
      display: flex;
      justify-content: space-between;
      font-size: 12px;
      font-weight: 800;
      margin-bottom: 5px;
      color: #fff;
    }
    .stars {
      color: var(--gold);
    }
    .review-body {
      font-size: 12.5px;
      color: #cbd5e1;
      line-height: 1.45;
    }

    /* FAQ */
    .faq-list {
      display: grid;
      gap: 9px;
      margin-bottom: 20px;
    }
    .faq-item {
      background: rgba(15, 23, 42, 0.78);
      border: 1px solid rgba(148, 163, 184, 0.22);
      border-radius: 12px;
      padding: 12px 14px;
      cursor: pointer;
    }
    .faq-q {
      font-size: 13.5px;
      font-weight: 800;
      color: #fff;
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 8px;
    }
    .faq-a {
      display: none;
      margin-top: 8px;
      font-size: 12.5px;
      color: #cbd5e1;
      line-height: 1.5;
      border-top: 1px solid rgba(148, 163, 184, 0.14);
      padding-top: 8px;
    }
    .faq-item.active .faq-a {
      display: block;
    }
    .faq-item.active .faq-icon {
      transform: rotate(45deg);
    }
    .faq-icon {
      color: var(--coursera-glow);
      font-size: 17px;
      font-weight: 800;
      transition: transform 0.2s;
    }

    /* Sticky Bottom Bar */
    .sticky-bar {
      position: fixed;
      bottom: 0;
      left: 0;
      right: 0;
      background: rgba(4, 8, 20, 0.95);
      backdrop-filter: blur(12px);
      border-top: 1px solid rgba(56, 189, 248, 0.35);
      padding: 10px 12px;
      z-index: 999;
      display: flex;
      justify-content: center;
      transform: translateY(100%);
      transition: transform 0.25s ease;
    }
    .sticky-bar.visible {
      transform: translateY(0);
    }
    .sticky-inner {
      max-width: 620px;
      width: 100%;
      display: grid;
      grid-template-columns: 1fr 1fr 1fr;
      gap: 7px;
    }
    .sticky-btn {
      padding: 11px 6px;
      border-radius: 10px;
      font-size: 11.5px;
      font-weight: 900;
      text-align: center;
      text-decoration: none;
      color: #fff;
      display: flex;
      align-items: center;
      justify-content: center;
      gap: 4px;
      white-space: nowrap;
    }
    .sticky-coursera {
      background: linear-gradient(135deg, #0056d2, #2563eb);
    }
    .sticky-edx {
      background: linear-gradient(135deg, #9333ea, #c026d3);
    }
    .sticky-wa {
      background: linear-gradient(135deg, #15803d, #22c55e);
    }

    /* Social Proof Toast */
    .buyer-toast {
      position: fixed;
      top: 14px;
      right: 14px;
      background: rgba(15, 23, 42, 0.96);
      border: 1px solid rgba(16, 185, 129, 0.5);
      border-radius: 12px;
      padding: 9px 13px;
      box-shadow: 0 12px 28px rgba(0, 0, 0, 0.5);
      z-index: 1000;
      font-size: 11.5px;
      color: #fff;
      display: flex;
      align-items: center;
      gap: 8px;
      opacity: 0;
      transform: translateY(-16px);
      pointer-events: none;
      transition: all 0.3s ease;
    }
    .buyer-toast.show {
      opacity: 1;
      transform: translateY(0);
    }
    .toast-sub {
      color: #6ee7b7;
      font-size: 10.5px;
      font-weight: 700;
    }
  </style>
</head>
<body>
  <div class="buyer-toast" id="buyerToast">
    <span>🎓</span>
    <div id="toastText"></div>
  </div>

  <div class="container">
    <!-- Top Brand Header -->
    <div class="brand-header">
      <div class="brand-logo">
        <div class="brand-crown">👑</div>
        <span>PrimeHub Store</span>
      </div>
      <div class="live-pill">
        <span class="pulse-dot"></span>
        IN STOCK • INSTANT DELIVERY
      </div>
    </div>

    <!-- Official Creative Banner -->
    <div class="hero-banner">
      <img src="/coursera-banner.jpg?v=3" alt="Coursera Premium 12 Months & edX Premium Org+ Official Banner">
    </div>

    <!-- Urgency / Stock Counter + Reset-on-Open Timer Button -->
    <div class="urgency-bar" id="mainUrgency">
      <div class="urgency-left">
        <span>⚡</span>
        <span>Live Stock: <span class="stock-badge" id="stockCount">187</span> left</span>
      </div>
      <button type="button" class="timer-btn" id="timerBtn" onclick="scrollToOffers()">
        ⏳ Offer Ends In <span class="timer-digits" id="offerTimer">14:59</span>
      </button>
    </div>

    <!-- Headline -->
    <div class="section-head" id="offerCards">
      <h1>Learn From World-Class Universities &amp; Top Tech Giants</h1>
      <p>Private ready-to-use accounts with dedicated Email &amp; Password &bull; Certificates on your own name &bull; 1-Month Warranty</p>
    </div>

    <!-- PLAN 1: COURSERA PREMIUM 12 MONTHS -->
    <div class="plan-card coursera-card">
      <span class="plan-top-badge badge-coursera">🔥 MOST POPULAR • BEST VALUE</span>
      <div class="plan-header">
        <div>
          <div class="plan-title">Coursera Premium 12 Months</div>
          <div class="plan-sub">Org+ Subscription &bull; Private Ready Account (Email &amp; Password)</div>
        </div>
        <div class="price-box">
          <div class="price-old">₹33,000/yr</div>
          <div class="price-now">Rs 650</div>
          <div class="price-period">12 Months Full Access</div>
        </div>
      </div>

      <div class="uni-strip">
        <span class="uni-chip">🏛️ Stanford</span>
        <span class="uni-chip">🔍 Google</span>
        <span class="uni-chip">🎓 Yale</span>
        <span class="uni-chip">💻 IBM</span>
        <span class="uni-chip">🏫 Univ. of Michigan</span>
        <span class="uni-chip">♾️ Meta</span>
      </div>

      <div class="spec-box">
        <div class="spec-heading">📋 Details &amp; Specifications</div>
        <p class="spec-desc">
          Get 12 months of Coursera Premium access with <strong>Org+</strong> and unlock a wide range of learning opportunities from leading universities and companies and <strong>1 month warranty</strong>.
        </p>
        <div class="spec-heading">⭐ Features Included</div>
        <ul class="feature-list">
          <li><span class="chk">✔</span> <span><strong>12 months</strong> of Coursera Premium access</span></li>
          <li><span class="chk">✔</span> <span><strong>Private account</strong> with dedicated email and password</span></li>
          <li><span class="chk">✔</span> <span>Access to <strong>premium courses</strong> and learning content</span></li>
          <li><span class="chk">✔</span> <span><strong>Certificates available</strong> upon successful course completion <strong>on your name</strong></span></li>
          <li><span class="chk">✔</span> <span>Learn from leading universities and companies</span></li>
          <li><span class="chk">✔</span> <span>Learn anytime and at your own pace</span></li>
          <li><span class="chk">✔</span> <span>Suitable for professional development, career growth, and skill enhancement</span></li>
        </ul>
      </div>

      <div class="access-note">
        🔐 <strong>Access Details:</strong> A ready-to-use private account will be provided with the required login credentials immediately after payment. Special pricing available for a limited time.
      </div>

      <a href="__WEB_COURSERA__" class="cta-btn cta-coursera" onclick="openPlan(event, 'coursera')">
        ✈️ Buy on Telegram Bot (Rs 650)
      </a>
      <a href="__WA_COURSERA__" target="_blank" rel="noopener" class="cta-btn cta-whatsapp" onclick="openWhatsApp(event, 'Coursera Premium 12 Months', 650.00, '__WA_COURSERA__')">
        💬 No Telegram? Order Directly on WhatsApp (Rs 650)
      </a>
      <div class="cta-subline">⚡ Instant UPI (PhonePe, GPay, Paytm) &amp; Crypto &bull; Choose Telegram or WhatsApp</div>
    </div>

    <!-- PLAN 2: EDX PREMIUM ORG+ 12 MONTHS -->
    <div class="plan-card edx-card">
      <span class="plan-top-badge badge-edx">📘 PARTNER OFFER • CAREER UPGRADE</span>
      <div class="plan-header">
        <div>
          <div class="plan-title">edX Premium Org+ 12 Months</div>
          <div class="plan-sub">Private Ready Account &bull; Dedicated Email &amp; Password</div>
        </div>
        <div class="price-box">
          <div class="price-old">₹25,000/yr</div>
          <div class="price-now">Rs 450</div>
          <div class="price-period">12 Months Full Access</div>
        </div>
      </div>

      <div class="spec-box">
        <div class="spec-heading">📋 Details &amp; Specifications</div>
        <p class="spec-desc">
          Get 12 months of edX Premium access with <strong>Org+</strong> and unlock verified university programs and industry certifications with <strong>1 month warranty</strong>.
        </p>
        <ul class="feature-list">
          <li><span class="chk">✔</span> <span><strong>12 months</strong> of edX Premium Org+ access</span></li>
          <li><span class="chk">✔</span> <span><strong>Private account</strong> with dedicated email and password</span></li>
          <li><span class="chk">✔</span> <span>Access to premium courses and learning content</span></li>
          <li><span class="chk">✔</span> <span><strong>Certificates available</strong> upon successful course completion <strong>on your name</strong></span></li>
          <li><span class="chk">✔</span> <span>Learn from top global universities &amp; companies at your own pace</span></li>
        </ul>
      </div>

      <a href="__WEB_EDX__" class="cta-btn cta-edx" onclick="openPlan(event, 'edx')">
        ✈️ Buy on Telegram Bot (Rs 450)
      </a>
      <a href="__WA_EDX__" target="_blank" rel="noopener" class="cta-btn cta-whatsapp" onclick="openWhatsApp(event, 'edX Premium Org+ 12 Months', 450.00, '__WA_EDX__')">
        💬 No Telegram? Order Directly on WhatsApp (Rs 450)
      </a>
      <div class="cta-subline">⚡ Dedicated Login Credentials &bull; 1-Month Replacement Warranty</div>
    </div>

    <!-- CURIOSITY / MORE TOOLS & CATEGORIES SHOWCASE -->
    <div class="discovery-box">
      <div class="discovery-title">🛍️ Explore More Tools Inside PrimeHub Store</div>
      <p class="discovery-sub">
        Looking for AI, Coding, Design, or Streaming subscriptions at wholesale rates? Tap any tool below to check live stock &amp; exclusive prices inside our Telegram Bot:
      </p>

      <div class="cat-block">
        <div class="cat-label">🤖 AI &amp; Developer Power Tools</div>
        <div class="tool-pills">
          <a href="https://t.me/__ESC_BOT__?start=chatgpt" class="tool-pill" onclick="openTool(event, 'chatgpt', 'ChatGPT Plus')">ChatGPT Plus <span class="arrow">↗</span></a>
          <a href="https://t.me/__ESC_BOT__?start=claude" class="tool-pill" onclick="openTool(event, 'claude', 'Claude AI')">Claude Pro / API <span class="arrow">↗</span></a>
          <a href="https://t.me/__ESC_BOT__?start=cursor" class="tool-pill" onclick="openTool(event, 'cursor', 'Cursor Pro')">Cursor Pro <span class="arrow">↗</span></a>
          <a href="https://t.me/__ESC_BOT__?start=gemini" class="tool-pill" onclick="openTool(event, 'gemini', 'Gemini AI Plus 6M')">Gemini AI Plus 6M <span class="arrow">↗</span></a>
          <a href="https://t.me/__ESC_BOT__?start=lovable" class="tool-pill" onclick="openTool(event, 'lovable', 'Lovable & Manus')">Lovable &amp; Manus <span class="arrow">↗</span></a>
          <a href="https://t.me/__ESC_BOT__?start=elevenlabs" class="tool-pill" onclick="openTool(event, 'elevenlabs', 'ElevenLabs')">ElevenLabs <span class="arrow">↗</span></a>
        </div>
      </div>

      <div class="cat-block">
        <div class="cat-label">🎨 Design, Office &amp; Productivity</div>
        <div class="tool-pills">
          <a href="https://t.me/__ESC_BOT__?start=canva" class="tool-pill" onclick="openTool(event, 'canva', 'Canva Pro')">Canva Pro (Private / Admin) <span class="arrow">↗</span></a>
          <a href="https://t.me/__ESC_BOT__?start=figma" class="tool-pill" onclick="openTool(event, 'figma', 'Figma Pro Edu')">Figma Pro Edu <span class="arrow">↗</span></a>
          <a href="https://t.me/__ESC_BOT__?start=office" class="tool-pill" onclick="openTool(event, 'office', 'Microsoft Office 365')">Microsoft Office 365 <span class="arrow">↗</span></a>
          <a href="https://t.me/__ESC_BOT__?start=notion" class="tool-pill" onclick="openTool(event, 'notion', 'Notion Plus')">Notion Plus <span class="arrow">↗</span></a>
          <a href="https://t.me/__ESC_BOT__?start=ilovepdf" class="tool-pill" onclick="openTool(event, 'ilovepdf', 'iLovePDF Premium')">iLovePDF Premium <span class="arrow">↗</span></a>
          <a href="https://t.me/__ESC_BOT__?start=windows" class="tool-pill" onclick="openTool(event, 'windows', 'Windows 11 Pro')">Windows 11 Pro Key <span class="arrow">↗</span></a>
        </div>
      </div>

      <div class="cat-block">
        <div class="cat-label">🎓 Learning, Streaming &amp; Privacy VPNs</div>
        <div class="tool-pills">
          <a href="https://t.me/__ESC_BOT__?start=udemy" class="tool-pill" onclick="openTool(event, 'udemy', 'Udemy Personal Plan')">Udemy Personal <span class="arrow">↗</span></a>
          <a href="https://t.me/__ESC_BOT__?start=duolingo" class="tool-pill" onclick="openTool(event, 'duolingo', 'Duolingo Super')">Duolingo Super 12M <span class="arrow">↗</span></a>
          <a href="https://t.me/__ESC_BOT__?start=youtube" class="tool-pill" onclick="openTool(event, 'youtube', 'YouTube Premium')">YouTube Premium <span class="arrow">↗</span></a>
          <a href="https://t.me/__ESC_BOT__?start=spotify" class="tool-pill" onclick="openTool(event, 'spotify', 'Spotify Premium')">Spotify Premium <span class="arrow">↗</span></a>
          <a href="https://t.me/__ESC_BOT__?start=nordvpn" class="tool-pill" onclick="openTool(event, 'nordvpn', 'NordVPN & Surfshark')">NordVPN / Surfshark <span class="arrow">↗</span></a>
        </div>
      </div>

      <a href="__WEB_SHOP__" class="cta-btn cta-store" onclick="openTool(event, 'shop', 'Browse All PrimeHub Products')">
        ✨ Open Full PrimeHub Catalog in Telegram (25+ Tools)
      </a>
      <a href="__WA_TOOLS__" target="_blank" rel="noopener" class="cta-btn cta-whatsapp" onclick="openWhatsApp(event, 'Other PrimeHub Digital Tools', 450.00, '__WA_TOOLS__')">
        💬 Don't Have Telegram? Chat on WhatsApp for All Tools
      </a>
    </div>

    <!-- HOW IT WORKS -->
    <div class="steps-card">
      <div class="steps-title">⚡ How Instant Delivery Works</div>
      <div class="step-row">
        <div class="step-num">1</div>
        <div class="step-text">
          <strong>Select Coursera (Rs 650) or edX (Rs 450)</strong>
          <span>Tap Buy to check out automatically on our Telegram Bot (@__ESC_BOT__) OR tap WhatsApp (+91 9867040500) to pay directly via UPI (PhonePe, GPay, Paytm) or Crypto.</span>
        </div>
      </div>
      <div class="step-row">
        <div class="step-num">2</div>
        <div class="step-text">
          <strong>Receive Your Ready Email &amp; Password</strong>
          <span>As soon as payment confirms, the bot sends your dedicated private login credentials automatically.</span>
        </div>
      </div>
      <div class="step-row">
        <div class="step-num">3</div>
        <div class="step-text">
          <strong>Set Your Name &amp; Earn Certificates</strong>
          <span>Log in, update your profile name inside Account Settings so every course certificate prints with your full name, and start learning!</span>
        </div>
      </div>
    </div>

    <!-- STUDENT & PRO REVIEWS -->
    <div class="reviews-grid">
      <div class="review-card">
        <div class="review-top">
          <span>Arjun Nair &bull; Data Science Learner</span>
          <span class="stars">★★★★★</span>
        </div>
        <div class="review-body">
          "Paid Rs 650 via UPI and got the Coursera email &amp; password within 30 seconds in Telegram. Enrolled in Google Data Analytics and IBM AI courses immediately. Best value!"
        </div>
      </div>
      <div class="review-card">
        <div class="review-top">
          <span>Sneha Patel &bull; MBA Student, Pune</span>
          <span class="stars">★★★★★</span>
        </div>
        <div class="review-body">
          "Bought both Coursera 12M and edX Org+ 12M. Completely private logins, no sharing issues, and my certificate came out with my own full name. Also grabbed Canva Pro from the bot!"
        </div>
      </div>
    </div>

    <!-- FAQ -->
    <div class="faq-list">
      <div class="faq-item active" onclick="toggleFaq(this)">
        <div class="faq-q">
          <span>Will my certificates show my own name?</span>
          <span class="faq-icon">+</span>
        </div>
        <div class="faq-a">
          Yes! After logging in with the dedicated email &amp; password provided, simply enter your full name in the profile/verification settings and every completed course certificate will carry your name.
        </div>
      </div>
      <div class="faq-item" onclick="toggleFaq(this)">
        <div class="faq-q">
          <span>Is this a private account or shared with others?</span>
          <span class="faq-icon">+</span>
        </div>
        <div class="faq-a">
          100% private! You receive a dedicated email and password assigned strictly to your order so your course progress, grades, and certificates stay completely yours.
        </div>
      </div>
      <div class="faq-item" onclick="toggleFaq(this)">
        <div class="faq-q">
          <span>What is covered under the 1-Month Warranty?</span>
          <span class="faq-icon">+</span>
        </div>
        <div class="faq-a">
          Both Coursera Premium 12 Months (Rs 650) and edX Premium Org+ 12 Months (Rs 450) come with a 1-month warranty. If any Org+ access issue occurs within the warranty window, our 24/7 support team in @__ESC_BOT__ replaces or restores it immediately.
        </div>
      </div>
      <div class="faq-item" onclick="toggleFaq(this)">
        <div class="faq-q">
          <span>How do I check other tools like ChatGPT, Canva, or Office 365?</span>
          <span class="faq-icon">+</span>
        </div>
        <div class="faq-a">
          Simply tap any tool badge above or click "Open Full PrimeHub Catalog" to launch @__ESC_BOT__ and browse all live deals with automated UPI delivery.
        </div>
      </div>
    </div>
  </div>

  <!-- STICKY BOTTOM TRIPLE CTA -->
  <div class="sticky-bar" id="stickyBar">
    <div class="sticky-inner">
      <a href="__WEB_COURSERA__" class="sticky-btn sticky-coursera" onclick="openPlan(event, 'coursera')">
        🎓 Coursera ₹650
      </a>
      <a href="__WEB_EDX__" class="sticky-btn sticky-edx" onclick="openPlan(event, 'edx')">
        📘 edX ₹450
      </a>
      <a href="__WA_COURSERA__" target="_blank" rel="noopener" class="sticky-btn sticky-wa" onclick="openWhatsApp(event, 'Coursera Premium 12 Months', 650.00, '__WA_COURSERA__')">
        💬 WhatsApp
      </a>
    </div>
  </div>

  <script>
    // Dynamic realistic stock counter (always random between 30 and 250 on open)
    (function() {
      const el = document.getElementById('stockCount');
      if (!el) return;
      let stockVal = Math.floor(Math.random() * (250 - 30 + 1)) + 30;
      el.textContent = stockVal;

      function scheduleDrop() {
        const delayMs = (Math.floor(Math.random() * 18) + 20) * 1000;
        setTimeout(function() {
          if (stockVal > 28) {
            stockVal -= 1;
            el.textContent = stockVal;
          }
          scheduleDrop();
        }, delayMs);
      }
      scheduleDrop();
    })();

    // Offer countdown timer button (resets fresh to 14:59 on every page open)
    (function() {
      const timerEl = document.getElementById('offerTimer');
      if (!timerEl) return;
      let remaining = 15 * 60 - 1;
      function updateTimer() {
        const mins = Math.floor(remaining / 60);
        const secs = remaining % 60;
        timerEl.textContent = (mins < 10 ? '0' : '') + mins + ':' + (secs < 10 ? '0' : '') + secs;
        if (remaining <= 0) {
          remaining = 15 * 60 - 1;
        } else {
          remaining -= 1;
        }
      }
      updateTimer();
      setInterval(updateTimer, 1000);
    })();

    function scrollToOffers() {
      const target = document.getElementById('offerCards');
      if (target) {
        target.scrollIntoView({ behavior: 'smooth', block: 'start' });
      }
    }

    function toggleFaq(el) {
      el.classList.toggle('active');
    }

    const stickyBar = document.getElementById('stickyBar');
    const mainUrgency = document.getElementById('mainUrgency');
    window.addEventListener('scroll', function() {
      if (mainUrgency && stickyBar) {
        const rect = mainUrgency.getBoundingClientRect();
        if (rect.bottom < 40) {
          stickyBar.classList.add('visible');
        } else {
          stickyBar.classList.remove('visible');
        }
      }
    });

    const buyers = [
      { name: "Rohan V. (Bangalore)", item: "Coursera Premium 12M (Rs 650)", time: "2m ago" },
      { name: "Anjali K. (Mumbai)", item: "edX Premium Org+ 12M (Rs 450)", time: "5m ago" },
      { name: "Karthik M. (Hyderabad)", item: "Coursera Premium 12M (Rs 650)", time: "7m ago" },
      { name: "Divya S. (Delhi)", item: "Coursera 12M + Canva Pro", time: "10m ago" },
      { name: "Pranav T. (Pune)", item: "edX Premium Org+ 12M (Rs 450)", time: "14m ago" }
    ];
    let toastIdx = 0;
    const buyerToast = document.getElementById('buyerToast');
    const toastText = document.getElementById('toastText');
    function showToast() {
      if (!buyerToast || !toastText) return;
      const b = buyers[toastIdx % buyers.length];
      toastText.innerHTML = "<strong>" + b.name + "</strong><div class='toast-sub'>Activated " + b.item + " &bull; " + b.time + "</div>";
      buyerToast.classList.add('show');
      setTimeout(function() {
        buyerToast.classList.remove('show');
      }, 3800);
      toastIdx++;
    }
    setTimeout(function() {
      showToast();
      setInterval(showToast, 9500);
    }, 2400);

    function redirectToTelegram(deepLink, webFallback) {
      let fallbackTimer = setTimeout(function() {
        window.location.href = webFallback;
      }, 500);
      window.addEventListener('blur', function() {
        clearTimeout(fallbackTimer);
      });
      window.location.href = deepLink;
    }

    function openPlan(e, plan) {
      if (e && e.preventDefault) e.preventDefault();
      const isCoursera = plan === 'coursera';
      const planName = isCoursera ? 'Coursera Premium 12 Months (Org+)' : 'edX Premium Org+ 12 Months';
      const planValue = isCoursera ? 650.00 : 450.00;
      const deepLink = isCoursera ? "__DEEP_COURSERA__" : "__DEEP_EDX__";
      const webFallback = isCoursera ? "__WEB_COURSERA__" : "__WEB_EDX__";

      try {
        if (typeof fbq === 'function') {
          fbq('track', 'Lead', {
            content_name: planName,
            content_category: 'Education & Certifications',
            value: planValue,
            currency: 'INR'
          });
          fbq('track', 'InitiateCheckout', {
            content_name: planName,
            value: planValue,
            currency: 'INR'
          });
        }
      } catch(err) {}
      redirectToTelegram(deepLink, webFallback);
    }

    function openTool(e, slug, label) {
      if (e && e.preventDefault) e.preventDefault();
      const deepLink = "tg://resolve?domain=__ESC_BOT__&start=" + encodeURIComponent(slug);
      const webFallback = "https://t.me/__ESC_BOT__?start=" + encodeURIComponent(slug);
      try {
        if (typeof fbq === 'function') {
          fbq('track', 'ViewContent', {
            content_name: label,
            content_category: 'Store Discovery'
          });
        }
      } catch(err) {}
      redirectToTelegram(deepLink, webFallback);
    }

    function openWhatsApp(e, label, val, waUrl) {
      if (e && e.preventDefault) e.preventDefault();
      try {
        if (typeof fbq === 'function') {
          fbq('track', 'Lead', {
            content_name: label + ' (WhatsApp)',
            content_category: 'WhatsApp Direct Order',
            value: val,
            currency: 'INR'
          });
          fbq('track', 'Contact', {
            content_name: label
          });
        }
      } catch(err) {}
      window.open(waUrl, '_blank', 'noopener') || (window.location.href = waUrl);
    }
  </script>
</body>
</html>
"""

    return (
        template
        .replace("__PIXEL_CODE__", pixel_code)
        .replace("__ESC_BOT__", esc_bot)
        .replace("__DEEP_COURSERA__", deep_coursera)
        .replace("__WEB_COURSERA__", web_coursera)
        .replace("__DEEP_EDX__", deep_edx)
        .replace("__WEB_EDX__", web_edx)
        .replace("__DEEP_SHOP__", deep_shop)
        .replace("__WEB_SHOP__", web_shop)
        .replace("__WA_COURSERA__", wa_coursera)
        .replace("__WA_EDX__", wa_edx)
        .replace("__WA_TOOLS__", wa_tools)
    )

