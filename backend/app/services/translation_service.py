"""
app/services/translation_service.py — Phase 7
─────────────────────────────────────────────
Handles multilingual translation using NLLB-200.
Loads the model lazily to conserve memory when not in use.
"""

import logging
from typing import Dict, Any

from app.api.schemas.analysis import DocumentAnalysisResponse

logger = logging.getLogger(__name__)

class TranslationService:
    def __init__(self):
        self.model_name = "facebook/nllb-200-distilled-600M"
        self._tokenizer = None
        self._model = None
        self._translator = None

        # NLLB-200 language codes map
        self.lang_map = {
            "Hindi": "hin_Deva",
            "Tamil": "tam_Taml",
            "Telugu": "tel_Telu",
            "Bengali": "ben_Beng",
            "Marathi": "mar_Deva",
            "English": "eng_Latn",
        }

    def _load_model(self):
        """Lazy load the translation pipeline."""
        if self._tokenizer is None or self._model is None:
            logger.info(f"Loading translation model {self.model_name} (this takes ~2GB RAM)...")
            from transformers import AutoTokenizer, AutoModelForSeq2SeqLM
            
            self._tokenizer = AutoTokenizer.from_pretrained(self.model_name, src_lang="eng_Latn")
            self._model = AutoModelForSeq2SeqLM.from_pretrained(self.model_name)
            logger.info("Translation model loaded successfully.")

    def translate_text(self, text: str, target_lang: str) -> str:
        """Translate a single piece of text from English to target language."""
        if not text or not text.strip():
            return text
            
        # Standardize language format
        tgt_code = self.lang_map.get(target_lang, target_lang)
        if tgt_code == "eng_Latn":
            return text  # Already English

        # In lightweight cloud mode (no local NLLB-200 / PyTorch), translate via configured LLM API.
        from app.config import LLM_PROVIDER
        if LLM_PROVIDER.lower() != "ollama":
            try:
                from app.services.llm_service import call_llm
                return call_llm(
                    f"Translate the following text accurately into {target_lang}. "
                    f"Preserve numbers, dates, names, and legal references. Output ONLY the translation.\n\n{text}",
                    system="You are a precise legal translator. Output only the translated text.",
                    require_json=False,
                ).strip()
            except Exception as e:
                logger.error("Cloud translation failed for '%s...': %s", text[:50], e)
                return text
            
        self._load_model()
        
        try:
            inputs = self._tokenizer(text, return_tensors="pt")
            forced_bos_token_id = self._tokenizer.convert_tokens_to_ids(tgt_code)
            
            translated_tokens = self._model.generate(
                **inputs, 
                forced_bos_token_id=forced_bos_token_id, 
                max_length=1024,
                repetition_penalty=1.2,
                no_repeat_ngram_size=3
            )
            return self._tokenizer.batch_decode(translated_tokens, skip_special_tokens=True)[0]
        except Exception as e:
            logger.error(f"Translation failed for '{text[:50]}...': {e}")
            return text  # Fallback to English

    def translate_analysis(self, analysis_data: dict, target_lang: str) -> dict:
        """
        Translates specific narrative fields in a DocumentAnalysisResponse JSON payload.
        Preserves original English structure for canonical facts, quotes, names, and numbers.
        """
        if target_lang not in self.lang_map and target_lang not in self.lang_map.values():
            logger.warning(f"Unsupported language requested: {target_lang}")
            return analysis_data
            
        tgt_code = self.lang_map.get(target_lang, target_lang)
        if tgt_code == "eng_Latn":
            return analysis_data

        logger.info(f"Translating analysis for document {analysis_data.get('document_id')} to {tgt_code}")
        
        # We work on a copy to avoid mutating the original (though it's usually passed by value via REST)
        translated = analysis_data.copy()
        
        # Helper to safely translate a field if it exists
        def safe_translate(val):
            if isinstance(val, str) and val.strip():
                return self.translate_text(val, tgt_code)
            return val

        # 1. Top-level narrative fields
        if "short_summary" in translated:
            translated["short_summary"] = safe_translate(translated["short_summary"])
        if "detailed_explanation" in translated:
            translated["detailed_explanation"] = safe_translate(translated["detailed_explanation"])
            
        # 2. FactReferences: Translate 'fact', but preserve 'quote'
        fact_lists = ["allegations_or_issues", "obligations", "required_actions"]
        for lst in fact_lists:
            if lst in translated and isinstance(translated[lst], list):
                new_list = []
                for item in translated[lst]:
                    if isinstance(item, dict) and "fact" in item:
                        new_item = item.copy()
                        new_item["fact"] = safe_translate(item["fact"])
                        new_list.append(new_item)
                    else:
                        new_list.append(item)
                translated[lst] = new_list
                
        # 3. Attention points (list of strings)
        if "attention_points" in translated and isinstance(translated["attention_points"], list):
            translated["attention_points"] = [safe_translate(pt) for pt in translated["attention_points"]]
            
        # 4. Difficult terms (LegalTerm)
        if "difficult_terms" in translated and isinstance(translated["difficult_terms"], list):
            new_terms = []
            for term in translated["difficult_terms"]:
                if isinstance(term, dict):
                    new_term = term.copy()
                    # Translate both term and explanation, but maybe keep english term? Let's translate both.
                    new_term["term"] = safe_translate(term.get("term", ""))
                    new_term["simple_explanation"] = safe_translate(term.get("simple_explanation", ""))
                    new_terms.append(new_term)
                else:
                    new_terms.append(term)
            translated["difficult_terms"] = new_terms
            
        # 5. Relevant Laws (RelevantLawExplanation)
        if "relevant_laws" in translated and isinstance(translated["relevant_laws"], list):
            new_laws = []
            for law in translated["relevant_laws"]:
                if isinstance(law, dict):
                    new_law = law.copy()
                    new_law["legal_principle"] = safe_translate(law.get("legal_principle", ""))
                    new_law["explanation"] = safe_translate(law.get("explanation", ""))
                    # preserve source_names and chunk_ids
                    new_laws.append(new_law)
                else:
                    new_laws.append(law)
            translated["relevant_laws"] = new_laws

        return translated

    def translate_lawyer_questions(self, data: dict, target_lang: str) -> dict:
        """
        Translates LawyerQuestionsResponse JSON payload.
        """
        if target_lang not in self.lang_map and target_lang not in self.lang_map.values():
            return data
            
        tgt_code = self.lang_map.get(target_lang, target_lang)
        if tgt_code == "eng_Latn":
            return data
            
        translated = data.copy()
        
        def safe_translate(val):
            if isinstance(val, str) and val.strip():
                return self.translate_text(val, tgt_code)
            return val
            
        if "groups" in translated and isinstance(translated["groups"], list):
            new_groups = []
            for group in translated["groups"]:
                if isinstance(group, dict):
                    new_group = group.copy()
                    new_group["topic"] = safe_translate(group.get("topic", ""))
                    
                    if "questions" in new_group and isinstance(new_group["questions"], list):
                        new_qs = []
                        for q in new_group["questions"]:
                            if isinstance(q, dict):
                                new_q = q.copy()
                                new_q["question_text"] = safe_translate(q.get("question_text", ""))
                                new_q["reason"] = safe_translate(q.get("reason", ""))
                                new_qs.append(new_q)
                            else:
                                new_qs.append(q)
                        new_group["questions"] = new_qs
                    new_groups.append(new_group)
                else:
                    new_groups.append(group)
            translated["groups"] = new_groups
            
        return translated

# Singleton instance
translator_service = TranslationService()
