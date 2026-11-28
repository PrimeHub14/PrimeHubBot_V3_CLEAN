from __future__ import annotations
import html
import re
import time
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
