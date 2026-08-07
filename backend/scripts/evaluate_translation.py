import time
from transformers import AutoTokenizer, AutoModelForSeq2SeqLM, pipeline

MODEL_NAME = "facebook/nllb-200-distilled-600M"

def evaluate_translation():
    print(f"Loading {MODEL_NAME}...")
    start_load = time.time()
    tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME)
    model = AutoModelForSeq2SeqLM.from_pretrained(MODEL_NAME)
    print(f"Loaded in {time.time() - start_load:.2f} seconds.")

    translator = pipeline(
        "translation",
        model=model,
        tokenizer=tokenizer,
        src_lang="eng_Latn",
        tgt_lang="hin_Deva",
        max_length=512
    )

    tests = [
        "The Tenant shall pay a monthly rent of Rs 25,000 to the Landlord on or before the 5th of every month.",
        "The court orders the defendant to cease and desist all unauthorized use of the plaintiff's trademark.",
        "Failure to vacate the premises by 2026-10-31 will result in legal action.",
        "This is an AI-generated analysis and does not constitute formal legal advice. Always consult a qualified advocate for legal matters."
    ]

    print("\n--- English to Hindi Translation Evaluation ---")
    for text in tests:
        print(f"\nOriginal (English): {text}")
        start_trans = time.time()
        result = translator(text)[0]['translation_text']
        print(f"Translated (Hindi): {result}")
        print(f"Time taken: {time.time() - start_trans:.2f} seconds")

if __name__ == "__main__":
    evaluate_translation()
