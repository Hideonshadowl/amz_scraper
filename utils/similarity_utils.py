import numpy as np
import spacy
from collections import defaultdict

# 加载spaCy模型（请确保已安装 en_core_web_lg）
nlp = spacy.load("en_core_web_lg")

# 缓存短语向量
phrase_vectors = {}

# 异常短语集合（在group_similar_phrases中可能用到）
EXCEPTIONS = {"male", "female"}


def preprocess_text(text):
    """
    对文本进行预处理：小写化、去除停用词并进行词形还原。
    返回词形还原后、去停用词的文本（用空格分隔）。
    """
    doc = nlp(text.lower())
    return " ".join([token.lemma_ for token in doc if not token.is_stop and not token.is_punct])


def get_phrase_vector(phrase):
    """
    获取短语的向量表示，并进行缓存以避免重复计算。
    """
    if phrase not in phrase_vectors:
        phrase_vectors[phrase] = nlp(phrase).vector
    return phrase_vectors[phrase]


def get_root(phrase):
    """
    获取短语的核心词（ROOT、主语或宾语），用于判断属性是否有重叠。
    """
    doc = nlp(phrase)
    return [
        token.text
        for token in doc
        if "subj" in token.dep_ or "obj" in token.dep_ or "ROOT" in token.dep_
    ]


def group_similar_phrases(phrases, similarity_threshold=0.67):
    """
    根据短语的相似度对短语进行分组。
    相似度采用余弦相似度，当超过 similarity_threshold 且有语义重叠时归为同组。
    优化策略：先对短语进行排序，再依次尝试归类。
    """
    phrases = sorted(set(phrases), key=lambda phrase: len(phrase))
    groups = defaultdict(list)

    # 预先计算向量和范数
    vectors = {}
    norms = {}
    roots = {}
    for phrase in phrases:
        preprocessed_phrase = preprocess_text(phrase)
        vectors[phrase] = get_phrase_vector(preprocessed_phrase)
        norms[phrase] = np.linalg.norm(vectors[phrase])
        roots[phrase] = get_root(preprocessed_phrase)

    for phrase in phrases:
        found_group = False
        phrase_vector = vectors[phrase]
        phrase_norm = norms[phrase]
        phrase_root = roots[phrase]

        for key in groups:
            key_vector = vectors[key]
            key_norm = norms[key]
            key_root = roots[key]

            # 如果phrase和key都在异常集合中，跳过
            if phrase in EXCEPTIONS and key in EXCEPTIONS:
                continue

            similarity = (
                np.dot(key_vector, phrase_vector) / (key_norm * phrase_norm)
                if key_norm != 0 and phrase_norm != 0
                else 0
            )

            # 判断是否有root重叠
            overlap = bool(set(phrase_root) & set(key_root))

            if overlap and similarity > similarity_threshold:
                groups[key].append(phrase)
                found_group = True
                break

        if not found_group:
            groups[phrase].append(phrase)

    return groups


def select_representative_labels(groups):
    """
    从分组结果中选出具有代表性的标签（key phrase）。
    将分组内短语向量聚合求质心，并选择距质心距离最小的短语作为代表性短语。
    若某组短语较少（<=3），则跳过。
    返回代表性短语列表。
    """
    representatives = {}
    for key, group in groups.items():
        if len(group) <= 3:
            continue
        vectors = [get_phrase_vector(phrase) for phrase in group]
        centroid = np.mean(vectors, axis=0)
        closest_phrase = min(
            group,
            key=lambda phrase: np.linalg.norm(
                get_phrase_vector(phrase) - centroid
            ),
        )
        representatives[key] = closest_phrase
    return list(representatives.values())
