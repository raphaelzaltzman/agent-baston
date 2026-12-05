"""
Agent conversationnel pour le site "baston".
Il cherche sur internet (DuckDuckGo, gratuit, sans clé) puis répond avec ton IA (ta clé API).
Si l'API échoue, il renvoie directement les résultats trouvés sur internet.

INSTALLATION :  pip install -r requirements.txt
LANCEMENT    :  python agent_baston_server.py      (serveur sur http://localhost:5000)
"""

import os
from flask import Flask, request, jsonify
from flask_cors import CORS
import requests

try:
    from ddgs import DDGS                      # nouveau nom du paquet
except ImportError:
    from duckduckgo_search import DDGS         # ancien nom

# ====== À ADAPTER SELON TON FOURNISSEUR ======
# Par défaut : service gratuit sans clé (Pollinations). Pour utiliser une vraie clé API
# (Groq, Gemini, OpenRouter, OpenAI...), renseigne API_KEY, API_URL et MODEL.
API_KEY = os.environ.get("API_KEY", "")  # définie dans les variables d'environnement de l'hébergeur
API_URL = os.environ.get("API_URL", "https://api.openai.com/v1/chat/completions")
MODEL = os.environ.get("MODEL", "gpt-4o-mini")
# =============================================

SYSTEM = (
    "Tu es l'assistant du site Baston. Tu réponds à toutes les questions de l'utilisateur "
    "dans sa langue, clairement et de façon concise. Tu es particulièrement à l'aise sur la "
    "baston au sens sportif (boxe, MMA, judo, self-défense, entraînement, grands combats). "
    "Appuie-toi sur les résultats de recherche internet fournis quand ils sont pertinents et "
    "cite les sources utiles. Si tu ne sais pas, dis-le. "
    "FORMAT : écris en texte brut. N'utilise jamais LaTeX, ni les symboles $, \\( \\), \\[ \\], "
    "ni Markdown (pas de **, #, ```). Pour les maths, utilise directement les vrais symboles "
    "Unicode : π, √, ², ³, ×, ÷, ≈, ≤, ≥ (par exemple : π ≈ 3,14159 ; aire = π × r²)."
)

app = Flask(__name__)
# Seuls ces sites peuvent appeler le serveur (modifiable via la variable ALLOWED_ORIGINS, séparés par des virgules)
ORIGINES = os.environ.get("ALLOWED_ORIGINS", "https://console.baston.fr").split(",")
CORS(app, origins=ORIGINES)


def chercher_sur_internet(question, n=5):
    try:
        with DDGS() as ddgs:
            return list(ddgs.text(question, max_results=n))
    except Exception as e:
        print("Recherche impossible :", e)
        return []


def formater_resultats(resultats):
    lignes = []
    for i, r in enumerate(resultats, 1):
        lignes.append(f"[{i}] {r.get('title','')}\n{r.get('body','')}\nURL: {r.get('href','')}")
    return "\n\n".join(lignes)


def appeler_ia(messages):
    headers = {"Content-Type": "application/json"}
    if API_KEY:
        headers["Authorization"] = f"Bearer {API_KEY}"
    rep = requests.post(
        API_URL,
        headers=headers,
        json={"model": MODEL, "messages": messages},
        timeout=60,
    )
    rep.raise_for_status()
    return rep.json()["choices"][0]["message"]["content"]


@app.route("/chat", methods=["POST"])
def chat():
    data = request.get_json(force=True)
    question = (data.get("message") or "").strip()
    historique = data.get("history", [])[-10:]   # on garde les 10 derniers messages
    if not question:
        return jsonify({"error": "Message vide"}), 400

    resultats = chercher_sur_internet(question)
    contexte = formater_resultats(resultats)

    messages = [{"role": "system", "content": SYSTEM}]
    messages += historique
    messages.append({
        "role": "user",
        "content": f"Question : {question}\n\nRésultats de recherche internet :\n{contexte or '(aucun résultat)'}",
    })

    sources = [{"title": r.get("title", ""), "url": r.get("href", "")} for r in resultats]

    try:
        reponse = appeler_ia(messages)
    except Exception as e:
        print("Erreur API :", e)
        if resultats:
            reponse = "Je n'ai pas pu joindre l'IA, mais voici ce que j'ai trouvé sur internet :\n\n" + contexte
        else:
            reponse = "Désolé, je n'ai pas pu joindre l'IA ni trouver de résultats. Réessaie dans un instant."

    return jsonify({"answer": reponse, "sources": sources})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
