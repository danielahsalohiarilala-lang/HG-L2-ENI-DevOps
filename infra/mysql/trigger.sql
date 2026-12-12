-- Trigger MySQL : un texte depose dans texte_brut arrive automatiquement dans le corpus.
-- A placer dans infra/mysql/trigger.sql (fichier volontairement sans accents).
-- Execution (depuis la racine du projet, PowerShell) :
--   Get-Content infra\mysql\trigger.sql -Raw | docker compose exec -T mysql sh -c 'mysql -uroot -p"$MYSQL_ROOT_PASSWORD" tantara'

SET GLOBAL log_bin_trust_function_creators = 1;

DROP TRIGGER IF EXISTS trg_texte_brut_to_corpus;

DELIMITER ;;
CREATE TRIGGER trg_texte_brut_to_corpus
AFTER INSERT ON texte_brut
FOR EACH ROW
BEGIN
  INSERT INTO texte_nettoye (id_raw, content, word_count, dedupe_hash, status)
  VALUES (
    NEW.id_raw,
    NEW.content,
    LENGTH(TRIM(NEW.content)) - LENGTH(REPLACE(TRIM(NEW.content), ' ', '')) + 1,
    SHA2(NEW.content, 256),
    'validated'
  );

  INSERT INTO corpus (genre, access_level, id_cleaned)
  SELECT 'tantara', 'public', id_cleaned
  FROM texte_nettoye
  WHERE id_raw = NEW.id_raw;
END;;
DELIMITER ;

-- Rattrapage : textes deja deposes avant la creation du trigger (sans effet s'il n'y en a pas)
INSERT INTO texte_nettoye (id_raw, content, word_count, dedupe_hash, status)
SELECT tb.id_raw,
       tb.content,
       LENGTH(TRIM(tb.content)) - LENGTH(REPLACE(TRIM(tb.content), ' ', '')) + 1,
       SHA2(tb.content, 256),
       'validated'
FROM texte_brut tb
LEFT JOIN texte_nettoye tn ON tn.id_raw = tb.id_raw
WHERE tn.id_raw IS NULL;

INSERT INTO corpus (genre, access_level, id_cleaned)
SELECT 'tantara', 'public', tn.id_cleaned
FROM texte_nettoye tn
LEFT JOIN corpus c ON c.id_cleaned = tn.id_cleaned
WHERE c.id_cleaned IS NULL;

SELECT COUNT(*) AS textes_dans_le_corpus FROM v_corpus_courant;