# content engine - throws topics at an LLM and gets platform-ready posts back
# works with openai but honestly you could point it at anything

from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import HTMLResponse
import json
import os
import uuid
from datetime import datetime
from pathlib import Path

app = FastAPI(title="AI Content Engine", version="1.0.0")

DATA_DIR = Path("data")
DATA_DIR.mkdir(exist_ok=True)
CONTENT_FILE = DATA_DIR / "content.json"
TEMPLATES_FILE = DATA_DIR / "templates.json"


def load_json(path, default=None):
    if path.exists():
        with open(path) as f:
            return json.load(f)
    return default if default is not None else []


def save_json(path, data):
    with open(path, "w") as f:
        json.dump(data, f, indent=2, default=str)


# ── Content Templates ──

DEFAULT_TEMPLATES = [
    {
        "name": "twitter_thread",
        "platform": "twitter",
        "system_prompt": "You are a viral Twitter thread writer. Write engaging, concise threads that drive engagement.",
        "user_prompt": "Write a Twitter thread about: {topic}\n\nRequirements:\n- 5-8 tweets\n- First tweet is a hook\n- Last tweet is a CTA\n- Use line breaks between tweets\n- Mark each tweet with [1/N] format",
        "max_tokens": 800,
    },
    {
        "name": "linkedin_post",
        "platform": "linkedin",
        "system_prompt": "You are a LinkedIn content strategist. Write professional posts that provide value and drive engagement.",
        "user_prompt": "Write a LinkedIn post about: {topic}\n\nRequirements:\n- Strong opening hook (first line matters most)\n- Use short paragraphs and line breaks\n- Include a question to drive comments\n- Professional but conversational tone\n- 150-300 words",
        "max_tokens": 500,
    },
    {
        "name": "instagram_caption",
        "platform": "instagram",
        "system_prompt": "You are an Instagram content creator. Write captions that are engaging and include relevant hashtags.",
        "user_prompt": "Write an Instagram caption about: {topic}\n\nRequirements:\n- Attention-grabbing first line\n- Storytelling or value-driven body\n- Clear CTA (comment, save, share)\n- 5-10 relevant hashtags at the end\n- Use emojis sparingly",
        "max_tokens": 400,
    },
    {
        "name": "tiktok_script",
        "platform": "tiktok",
        "system_prompt": "You are a TikTok content creator. Write short, punchy video scripts that hook viewers in the first 2 seconds.",
        "user_prompt": "Write a TikTok video script about: {topic}\n\nFormat:\n[HOOK - first 2 seconds]\n[BODY - main content, 15-30 seconds]\n[CTA - end screen]\n\nKeep it conversational, fast-paced, and engaging.",
        "max_tokens": 300,
    },
    {
        "name": "blog_outline",
        "platform": "blog",
        "system_prompt": "You are an SEO content strategist. Create blog outlines optimized for search and readability.",
        "user_prompt": "Create a detailed blog post outline about: {topic}\n\nInclude:\n- SEO-optimized title (with primary keyword)\n- Meta description (155 chars)\n- H2 and H3 headings\n- Key points under each heading\n- Suggested word count per section\n- Internal/external linking opportunities",
        "max_tokens": 600,
    },
]


def init_templates():
    if not TEMPLATES_FILE.exists():
        save_json(TEMPLATES_FILE, DEFAULT_TEMPLATES)


# ── Content Generation (mock - swap with real LLM) ──

def generate_with_llm(system_prompt, user_prompt, api_key=None, max_tokens=500):
    """Hit the LLM. Falls back to placeholder text if no API key is set."""
    api_key = api_key or os.environ.get("OPENAI_API_KEY")

    if api_key:
        import requests as req
        resp = req.post(
            "https://api.openai.com/v1/chat/completions",
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            json={
                "model": "gpt-3.5-turbo",
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                "max_tokens": max_tokens,
                "temperature": 0.8,  # spicy enough without going off the rails
            },
            timeout=30,
        )
        resp.raise_for_status()
        return resp.json()["choices"][0]["message"]["content"]
    else:
        # Demo mode - return placeholder
        return f"[AI Generated Content]\n\nTopic: {user_prompt}\n\n(Set OPENAI_API_KEY environment variable to enable real AI generation)\n\nThis is where your generated content would appear. The engine supports any OpenAI-compatible API."


# ── API Routes ──

@app.on_event("startup")
async def startup():
    init_templates()


@app.get("/", response_class=HTMLResponse)
async def dashboard():
    return DASHBOARD_HTML


@app.get("/api/templates")
async def list_templates():
    return load_json(TEMPLATES_FILE, DEFAULT_TEMPLATES)


@app.post("/api/templates")
async def create_template(request: Request):
    template = await request.json()
    templates = load_json(TEMPLATES_FILE, [])
    templates.append(template)
    save_json(TEMPLATES_FILE, templates)
    return template


@app.post("/api/generate")
async def generate_content(request: Request):
    body = await request.json()
    topic = body.get("topic")
    template_name = body.get("template")
    if not topic or not template_name:
        raise HTTPException(400, "Need 'topic' and 'template'")

    templates = load_json(TEMPLATES_FILE, DEFAULT_TEMPLATES)
    template = next((t for t in templates if t["name"] == template_name), None)
    if not template:
        raise HTTPException(404, f"Template '{template_name}' not found")

    user_prompt = template["user_prompt"].replace("{topic}", topic)
    content = generate_with_llm(
        template["system_prompt"],
        user_prompt,
        api_key=body.get("api_key"),
        max_tokens=template.get("max_tokens", 500),
    )

    record = {
        "id": str(uuid.uuid4())[:8],
        "topic": topic,
        "template": template_name,
        "platform": template["platform"],
        "content": content,
        "created_at": datetime.now().isoformat(),
    }

    history = load_json(CONTENT_FILE, [])
    history.append(record)
    save_json(CONTENT_FILE, history)

    return record


@app.post("/api/generate/batch")
async def generate_batch(request: Request):
    # bulk mode - give it a topic and it'll hit every template
    body = await request.json()
    topic = body.get("topic")
    template_names = body.get("templates", [])
    if not topic or not template_names:
        raise HTTPException(400, "Need 'topic' and 'templates' list")

    results = []
    templates = load_json(TEMPLATES_FILE, DEFAULT_TEMPLATES)
    # TODO: parallelize this? sequential LLM calls are painfully slow
    for name in template_names:
        template = next((t for t in templates if t["name"] == name), None)
        if not template:
            continue
        user_prompt = template["user_prompt"].replace("{topic}", topic)
        content = generate_with_llm(template["system_prompt"], user_prompt, max_tokens=template.get("max_tokens", 500))
        record = {
            "id": str(uuid.uuid4())[:8],
            "topic": topic,
            "template": name,
            "platform": template["platform"],
            "content": content,
            "created_at": datetime.now().isoformat(),
        }
        results.append(record)

    history = load_json(CONTENT_FILE, [])
    history.extend(results)
    save_json(CONTENT_FILE, history)

    return results


@app.get("/api/history")
async def get_history(limit: int = 50):
    history = load_json(CONTENT_FILE, [])
    return history[-limit:]


# ── Dashboard ──

DASHBOARD_HTML = """<!DOCTYPE html>
<html>
<head>
<meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>AI Content Engine</title>
<style>
  * { margin:0; padding:0; box-sizing:border-box; }
  body { font-family:'Segoe UI',sans-serif; background:#0c0c1d; color:#e2e8f0; padding:32px; }
  .container { max-width:1000px; margin:0 auto; }
  h1 { font-size:28px; margin-bottom:4px; } h1 span { color:#a78bfa; }
  .sub { color:#64748b; margin-bottom:32px; font-size:15px; }
  .grid { display:grid; grid-template-columns:1fr 1fr; gap:20px; }
  .card { background:#13132b; border:1px solid #1e1e3f; border-radius:12px; padding:24px; }
  h2 { font-size:17px; margin-bottom:14px; color:#f0f0ff; }
  label { display:block; font-size:13px; color:#94a3b8; margin:10px 0 4px; }
  input,textarea,select { width:100%; padding:10px; border-radius:8px; border:1px solid #2a2a4a; background:#0c0c1d; color:#e2e8f0; font-size:14px; }
  textarea { height:100px; resize:vertical; font-family:monospace; }
  .btn { background:#7c3aed; color:#fff; border:none; padding:12px 20px; border-radius:8px; cursor:pointer; font-size:14px; font-weight:600; width:100%; margin-top:14px; }
  .btn:hover { background:#6d28d9; }
  .btn-sm { width:auto; padding:6px 14px; margin:4px 4px 0 0; font-size:13px; }
  .output { background:#0c0c1d; border:1px solid #2a2a4a; border-radius:8px; padding:16px; font-size:14px; white-space:pre-wrap; min-height:200px; color:#cbd5e1; line-height:1.6; max-height:500px; overflow-y:auto; }
  .templates { display:flex; flex-wrap:wrap; gap:8px; margin-bottom:14px; }
  .tmpl { padding:6px 14px; border-radius:6px; border:1px solid #2a2a4a; background:#1a1a3a; font-size:13px; cursor:pointer; color:#a78bfa; }
  .tmpl:hover,.tmpl.active { background:#7c3aed; color:#fff; border-color:#7c3aed; }
  .platform-badge { font-size:11px; background:#1e1e3f; padding:2px 8px; border-radius:4px; color:#818cf8; }
</style>
</head>
<body>
<div class="container">
  <h1><span>AI</span> Content Engine</h1>
  <p class="sub">Generate platform-optimized content from a single topic</p>
  <div class="grid">
    <div class="card">
      <h2>Generate Content</h2>
      <label>Topic</label>
      <input type="text" id="topic" placeholder="e.g., 5 productivity tips for remote workers">
      <label>Template</label>
      <div class="templates" id="templates"></div>
      <button class="btn" onclick="generate()">Generate Content</button>
      <button class="btn btn-sm" onclick="generateAll()" style="background:#4c1d95;margin-top:8px;width:100%">Generate for ALL Platforms</button>
    </div>
    <div class="card">
      <h2>Output</h2>
      <div class="output" id="output">Select a template and enter a topic to generate content...</div>
    </div>
  </div>
</div>
<script>
let selectedTemplate = '';
async function loadTemplates() {
  const res = await fetch('/api/templates');
  const templates = await res.json();
  document.getElementById('templates').innerHTML = templates.map(t =>
    `<div class="tmpl" onclick="selectTemplate('${t.name}',this)">${t.name.replace(/_/g,' ')} <span class="platform-badge">${t.platform}</span></div>`
  ).join('');
}
function selectTemplate(name, el) {
  document.querySelectorAll('.tmpl').forEach(e => e.classList.remove('active'));
  el.classList.add('active');
  selectedTemplate = name;
}
async function generate() {
  const topic = document.getElementById('topic').value;
  if (!topic || !selectedTemplate) { alert('Enter a topic and select a template'); return; }
  document.getElementById('output').textContent = 'Generating...';
  const res = await fetch('/api/generate', { method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({topic, template:selectedTemplate}) });
  const data = await res.json();
  document.getElementById('output').textContent = data.content || JSON.stringify(data, null, 2);
}
async function generateAll() {
  const topic = document.getElementById('topic').value;
  if (!topic) { alert('Enter a topic'); return; }
  document.getElementById('output').textContent = 'Generating for all platforms...';
  const tRes = await fetch('/api/templates');
  const templates = await tRes.json();
  const names = templates.map(t => t.name);
  const res = await fetch('/api/generate/batch', { method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({topic, templates:names}) });
  const data = await res.json();
  document.getElementById('output').textContent = data.map(d => `=== ${d.platform.toUpperCase()} (${d.template}) ===\\n${d.content}`).join('\\n\\n');
}
loadTemplates();
</script>
</body>
</html>"""

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8802)
