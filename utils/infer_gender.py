# -------------------- Gender Inference --------------------

def infer_gender(civility: str | None) -> int:
    if not civility:
        return 0
    norm = civility.strip().lower().replace(".", "")
    female_terms = {"miss", "dottssa", "mad", "madame", "mademoiselle", "sigra","ms"}
    male_terms = {"mister", "dott", "monsi", "monsieur", "mr", "sig", "geom", "ing"}
    if norm in female_terms:
        return 2
    if norm in male_terms:
        return 1
    return 0