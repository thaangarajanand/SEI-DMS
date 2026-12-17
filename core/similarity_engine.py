from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from database.db_manager import db

def compute_similarities(similarity_threshold: float = 0.75):
    conn = db.get_conn()
    conn.execute("DELETE FROM similarity_pairs")

    dup_hashes = conn.execute("""
        SELECT sha256_hash FROM files
        WHERE sha256_hash IS NOT NULL AND sha256_hash != ''
        GROUP BY sha256_hash HAVING COUNT(*) > 1
    """).fetchall()

    for row in dup_hashes:
        h = row["sha256_hash"]
        matching_files = conn.execute("SELECT id FROM files WHERE sha256_hash = ? ORDER BY id ASC", (h,)).fetchall()
        ids = [m["id"] for m in matching_files]
        for i in range(len(ids)):
            for j in range(i + 1, len(ids)):
                conn.execute("""
                    INSERT INTO similarity_pairs (file_id_1, file_id_2, similarity_score, match_type)
                    VALUES (?, ?, 100.0, 'Exact Duplicate (SHA-256)')
                """, (ids[i], ids[j]))

    docs = conn.execute("""
        SELECT id, sha256_hash, extracted_text FROM files
        WHERE extracted_text IS NOT NULL AND LENGTH(TRIM(extracted_text)) > 40
        LIMIT 2000
    """).fetchall()

    if len(docs) >= 2:
        doc_ids = [d["id"] for d in docs]
        hashes = [d["sha256_hash"] for d in docs]
        corpus = [d["extracted_text"] for d in docs]

        vectorizer = TfidfVectorizer(stop_words="english", ngram_range=(1, 2), max_features=5000)
        tfidf_matrix = vectorizer.fit_transform(corpus)
        cos_sim = cosine_similarity(tfidf_matrix)

        n = len(doc_ids)
        for i in range(n):
            for j in range(i + 1, n):
                if hashes[i] == hashes[j]:
                    continue
                score = float(cos_sim[i, j])
                if score >= similarity_threshold:
                    conn.execute("""
                        INSERT INTO similarity_pairs (file_id_1, file_id_2, similarity_score, match_type)
                        VALUES (?, ?, ?, 'Content Similarity (TF-IDF Cosine)')
                    """, (doc_ids[i], doc_ids[j], round(score * 100, 2)))

    conn.commit()
