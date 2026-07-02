from chatbot.intent import detecter_intention
from chatbot.reponse import generer_reponse

def chat(message: str) -> str:
    """Traiter un message et retourner une réponse."""
    if not message or not message.strip():
        return "❓ Posez-moi une question sur la météo africaine !"
    analyse  = detecter_intention(message)
    reponse  = generer_reponse(analyse)
    return reponse

if __name__ == "__main__":
    print("=== MeteoBot — Test interactif ===")
    print("Tapez 'exit' pour quitter\n")
    while True:
        msg = input("Vous : ").strip()
        if msg.lower() == "exit":
            break
        print(f"Bot  : {chat(msg)}\n")