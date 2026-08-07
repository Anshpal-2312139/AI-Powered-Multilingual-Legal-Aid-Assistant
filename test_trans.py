from backend.app.services.translation_service import translator_service

print("Testing Hindi translation...")
test_str = "What are the deadlines for filing this lawsuit?"
result = translator_service.translate_text(test_str, "Hindi")
print("Hindi:", result.encode("utf-8").decode("utf-8"))

test_json = {
    "groups": [
        {
            "topic": "Deadlines",
            "questions": [
                {
                    "question_text": "What are the deadlines for filing this lawsuit?",
                    "reason": "You need to know the statute of limitations."
                }
            ]
        }
    ]
}
result_json = translator_service.translate_lawyer_questions(test_json, "Hindi")
print("JSON:", result_json)
