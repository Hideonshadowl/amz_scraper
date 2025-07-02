import time
import pymysql
import json
from utils.logging_utils import get_logger
from hashlib import md5

# Set up module logger
logger = get_logger(__name__)

DB_CONFIG = {
    'user': 'read_write',
    'password': 'Yuwen123!',
    'host': '18.138.160.101',
    'port': 3306,
    'database': 'aigc_studio',
}

FIXED_COLUMNS = [
    "asin", "reviewer", "title", "review", "date", "rating", "gender", "age",
    "profession", "positive_aspects", "negative_aspects", "wish_to_have",
    "purchase_motivation", "usage_scenario", "helpful_count", "media_links"
]

DEFAULT_ATTRIBUTES = [
    {"attribute": "gender", "explanation": "gender of the reviewer(male, female), you can guess by name",
     "chart_type": "pie"},
    {"attribute": "age", "explanation": "estimated age of the reviewer", "chart_type": "bar"},
    {"attribute": "positive_aspects",
     "explanation": "Key favorable features, qualities, or benefits highlighted about the product; multiple aspects are separated by ';'; ",
     "chart_type": "bar"},
    {"attribute": "negative_aspects",
     "explanation": "Key unfavorable features, issues, or drawbacks highlighted about the product; multiple aspects are separated by ';'",
     "chart_type": "bar"},
    {"attribute": "wish_to_have",
     "explanation": "Unmet user needs or features desired for product enhancement, based on user feedback",
     "chart_type": "pie"},
    {"attribute": "usage_scenario",
     "explanation": "Specific contexts, environments, or times where the product is intended to be or has been used",
     "chart_type": "pie"},
    {"attribute": "purchase_motivation",
     "explanation": "Underlying reasons or triggers that led the user to decide to buy the product",
     "chart_type": "pie"},
]


def get_connection():
    """尝试获取数据库连接，如果失败每隔一分钟重试一次"""
    while True:
        try:
            # 尝试连接数据库
            connection = pymysql.connect(**DB_CONFIG)
            return connection
        except pymysql.MySQLError as e:
            print(f"连接失败: {e}. 一分钟后重试...")
            time.sleep(60)  # 每隔一分钟重试


def load_existing_reviews(product_category):
    reviews = set()
    conn = pymysql.connect(**DB_CONFIG)
    cur = conn.cursor()
    tag_id = get_tag_id(product_category)
    query = """
        SELECT asin, reviewer, title
        FROM amazon_scraped_reviews
        WHERE tag_id = %s;
    """
    cur.execute(query, (tag_id,))
    rows = cur.fetchall()
    for row in rows:
        key = (row[0], row[1], row[2])
        reviews.add(key)
    cur.close()
    conn.close()
    return reviews


def save_review_into_db(asin, reviewer, rating, title, review_text, style, date, product_category):
    conn = get_connection()
    cur = conn.cursor()
    unique_hash = md5((asin + reviewer + title).encode()).hexdigest()
    tag_id = get_tag_id(product_category)

    query = """
    INSERT INTO amazon_scraped_reviews (unique_hash, tag_id, asin, reviewer, title, review, date, rating, helpful_count, media_links)
    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
    ON DUPLICATE KEY UPDATE 
        unique_hash=VALUES(unique_hash);
    """
    data = (unique_hash, tag_id, asin, reviewer, title, review_text, date, rating, None, None)
    cur.execute(query, data)
    conn.commit()
    cur.close()
    conn.close()


def save_reviews_into_db(reviews, product_category):
    """
    新增的批量插入函数。
    reviews是一个列表，其中每个元素是包含review相关字段的字典。
    """
    if not reviews:
        return
    conn = get_connection()
    cur = conn.cursor()
    tag_id = get_tag_id(product_category)

    query = """
    INSERT INTO amazon_scraped_reviews (unique_hash, tag_id, asin, reviewer, title, review, date, rating, helpful_count, media_links)
    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
    ON DUPLICATE KEY UPDATE 
        unique_hash=VALUES(unique_hash),
        helpful_count=VALUES(helpful_count),
        media_links=VALUES(media_links);
    """

    data_list = []
    for r in reviews:
        asin = r['asin']
        reviewer = r['reviewer']
        rating = r['rating']
        title = r['title']
        review_text = r['review_text']
        style = r['style']
        date = r['date']
        helpful_count = r.get('helpful_count')
        media_links = r.get('media_links')

        unique_hash = md5((asin + reviewer + title).encode()).hexdigest()
        data = (unique_hash, tag_id, asin, reviewer, title, review_text, date, rating, helpful_count, media_links)
        data_list.append(data)

    cur.executemany(query, data_list)
    conn.commit()
    cur.close()
    conn.close()


def get_tag_name(product_category):
    """
    Retrieve the category ID for a given product category.

    Parameters:
    - cur: The database cursor object.
    - product_category: The name of the product category.

    Returns:
    - int: The ID of the category if found, otherwise None.
    """
    conn = get_connection()
    cur = conn.cursor()

    #cur.execute("SELECT id FROM amazon_categories WHERE category_name = %s", (product_category,))

    cur.execute("SELECT tag_name FROM tag WHERE tag_id = %s", (product_category,))

    result = cur.fetchone()
    cur.close()
    conn.close()
    if result:
        return result[0]


def get_tag_id(product_category):
    if product_category == 'general':
        return 0
    return product_category
    """
    Retrieve the category ID for a given product category.

    Parameters:
    - cur: The database cursor object.
    - product_category: The name of the product category.

    Returns:
    - int: The ID of the category if found, otherwise None.
    """
    # conn = get_connection()
    # cur = conn.cursor()
    #
    # #cur.execute("SELECT id FROM amazon_categories WHERE category_name = %s", (product_category,))
    #
    # cur.execute("SELECT tag_id FROM tag WHERE tag_name = %s", (product_category,))
    #
    # result = cur.fetchone()
    # cur.close()
    # conn.close()
    # if result:
    #     return result[0]


def get_reviews_from_db(product_category, asins=None):
    conn = get_connection()
    cur = conn.cursor(pymysql.cursors.DictCursor)
    tag_id = get_tag_id(product_category)
    if asins:
        placeholders = ','.join(['%s'] * len(asins))
        query = f"SELECT * FROM amazon_scraped_reviews WHERE tag_id = %s AND analyzed = 0 AND asin IN ({placeholders})"
        params = [tag_id] + asins
    else:
        query = "SELECT * FROM amazon_scraped_reviews WHERE tag_id=%s AND analyzed=0"
        params = [tag_id]
    cur.execute(query, params)
    rows = cur.fetchall()
    cur.close()
    conn.close()
    return rows


def update_reviews_in_db(processed_data):
    """
    批量更新已处理的reviews到数据库中。
    processed_data是一个列表，每个元素为 (unique_hash, attr_values) 的元组。

    attr_values中的数据需要分为固定列(FIXED_COLUMNS)和other_data列。
    仅更新本次attr_values中包含的固定列和other_data，未提供的固定列不更新。
    """
    if not processed_data:
        return

    conn = pymysql.connect(**DB_CONFIG)
    cur = conn.cursor()

    # 对于每个review，动态生成SET子句和values
    for unique_hash, attr_values in processed_data:
        # 分离固定列和other_data列
        fixed_attributes = {k: v for k, v in attr_values.items() if k in FIXED_COLUMNS}
        other_data_attributes = {k: v for k, v in attr_values.items() if k not in FIXED_COLUMNS and v != "N/A"}

        set_clauses = []
        values = []

        # 仅更新在fixed_attributes中出现的列
        for col in fixed_attributes:
            set_clauses.append(f"{col} = %s")
            values.append(fixed_attributes[col])

        # 更新other_data
        if other_data_attributes:
            set_clauses.append("other_data = %s")
            values.append(json.dumps(other_data_attributes))

        # 分析标记设为1
        set_clauses.append("analyzed = 1")

        # 如果本次没有任何可更新列（除analyzed外），则只更新analyzed字段
        if not set_clauses:
            # 理论上不太可能出现，因为analyzed总会被更新，但这里留个保险
            set_clauses = ["analyzed = 1"]

        set_clause_str = ", ".join(set_clauses)

        # 追加unique_hash到条件部分
        values.append(unique_hash)

        query = f"""
            UPDATE amazon_scraped_reviews 
            SET {set_clause_str}
            WHERE unique_hash = %s
        """
        cur.execute(query, tuple(values))

    conn.commit()
    cur.close()
    conn.close()


def update_review_in_db(unique_hash, other_attributes):
    fixed_attributes = {}
    other_data_attributes = {}

    for key, value in other_attributes.items():
        if key in FIXED_COLUMNS:
            fixed_attributes[key] = value
        else:
            other_data_attributes[key] = value

    # Remove items from other_data_attributes where the value is 'N/A'
    other_data_attributes = {k: v for k, v in other_data_attributes.items() if v != 'N/A'}

    # Create the SET clauses for both fixed and other_data attributes
    set_clauses = [f"{col} = %s" for col in fixed_attributes.keys()]

    # If there are other_data attributes, add its SET clause
    if other_data_attributes:
        set_clauses.append("other_data = %s")

    # Add the analyzed flag set clause
    set_clauses.append("analyzed = 1")

    set_clause_str = ", ".join(set_clauses)

    # Gather the values in the order they will appear in the query
    update_values = list(fixed_attributes.values())
    if other_data_attributes:
        update_values.append(json.dumps(other_data_attributes))
    update_values.append(unique_hash)

    conn = pymysql.connect(**DB_CONFIG)
    cur = conn.cursor()
    query = f"""
        UPDATE amazon_scraped_reviews 
        SET {set_clause_str}
        WHERE unique_hash = %s;
    """
    cur.execute(query, tuple(update_values))
    conn.commit()
    print(f"Updated review with hash {unique_hash}.")
    cur.close()
    conn.close()


def get_attributes_for_category(product_category):
    """
    Retrieve the attributes for a given product category.

    Parameters:
    - product_category: The name of the product category.

    Returns:
    - list: A list of dictionaries containing attribute details.
    """
    conn = None
    try:
        # Connect to the database
        conn = pymysql.connect(**DB_CONFIG, cursorclass=pymysql.cursors.DictCursor)
        cur = conn.cursor()

        # Get category ID
        tag_id = get_tag_id(product_category)
        if tag_id is None:
            print(f"Category '{product_category}' not found in the database.")
            return DEFAULT_ATTRIBUTES

        # Query attributes for the category
        query = "SELECT attribute, explanation, chart_type FROM amazon_review_attributes WHERE tag_id = %s"
        cur.execute(query, (tag_id,))
        attributes = cur.fetchall()

        return attributes if attributes else DEFAULT_ATTRIBUTES

    except pymysql.MySQLError as e:
        print(f"Database error while fetching attributes: {e}")
        return DEFAULT_ATTRIBUTES

    finally:
        if conn:
            conn.close()


def fetch_reviews_from_db(product_category, asins=None):
    """
    Fetch reviews from the database for a given product category, optionally filtering by ASINs.

    :param product_category: The product category to fetch reviews for.
    :param asins: A list of ASINs to filter the reviews. If None, all ASINs are included.
    :return: A list of reviews.
    """
    connection = pymysql.connect(**DB_CONFIG)
    try:
        tag_id = get_tag_id(product_category)
        with connection.cursor(pymysql.cursors.DictCursor) as cursor:
            query_sql = """
                SELECT * FROM amazon_scraped_reviews 
                WHERE tag_id = %s AND analyzed = 1
            """
            params = [tag_id]

            # Add filtering by ASINs if provided
            if asins:
                asin_placeholders = ', '.join(['%s'] * len(asins))
                query_sql += f" AND asin IN ({asin_placeholders})"
                params.extend(asins)

            cursor.execute(query_sql, params)
            rows = cursor.fetchall()
            reviews = []
            for row in rows:
                review = dict(row)
                if "other_data" in review and review["other_data"]:
                    try:
                        other_data = json.loads(review["other_data"])
                        other_data = {k: v for k, v in other_data.items() if v not in ["N/A", ""]}
                        review.update(other_data)
                    except json.JSONDecodeError as e:
                        logger.error(f"JSON decode error: {e}")
                reviews.append(review)
            return reviews
    except Exception as e:
        logger.error(f"Error fetching reviews from DB: {e}")
        return []
    finally:
        connection.close()


def insert_into_database(data, product_category, asin, attribute):
    connection = pymysql.connect(**DB_CONFIG)
    tag_id = get_tag_id(product_category)
    try:
        with connection.cursor() as cursor:
            delete_sql = """
                DELETE FROM amazon_review_attribute_statistics 
                WHERE asin = %s and attribute = %s
            """
            cursor.execute(delete_sql, (asin, attribute))
            modified_data = [(tag_id,) + tuple(item) for item in data]
            insert_sql = """
                INSERT INTO amazon_review_attribute_statistics 
                (tag_id, asin, attribute, keyphrase, frequency, phrases, hashcodes) 
                VALUES (%s, %s, %s, %s, %s, %s, %s)
            """
            cursor.executemany(insert_sql, modified_data)
        connection.commit()
    except Exception as e:
        connection.rollback()
        logger.error(f"Error inserting into DB for ASIN {asin}: {e}")
    finally:
        connection.close()


def asin_exists_in_db(asin):
    connection = pymysql.connect(**DB_CONFIG)
    try:
        with connection.cursor() as cursor:
            query_sql = """
                SELECT COUNT(*) 
                FROM amazon_review_attribute_statistics 
                WHERE asin = %s
            """
            cursor.execute(query_sql, (asin,))
            result = cursor.fetchone()
            return result[0] > 0
    except Exception as e:
        logger.error(f"Error checking ASIN in DB: {e}")
        return False
    finally:
        connection.close()


def get_groups_db(asin, attribute):
    connection = pymysql.connect(**DB_CONFIG)
    try:
        with connection.cursor(pymysql.cursors.DictCursor) as cursor:
            sql = "SELECT keyphrase FROM amazon_review_attribute_statistics WHERE asin = %s AND attribute = %s;"
            cursor.execute(sql, (asin, attribute))
            results = cursor.fetchall()
            if not results:
                return None
            keyphrases = [result["keyphrase"] for result in results]
            return keyphrases
    except Exception as e:
        logger.error(f"Error fetching groups from DB: {e}")
        return None
    finally:
        connection.close()


def fetch_review_attribute_statistics_from_db(asin, attribute):
    conn = get_connection()
    try:
        with conn.cursor(pymysql.cursors.DictCursor) as cursor:
            sql = "SELECT keyphrase, frequency FROM amazon_review_attribute_statistics WHERE asin = %s AND attribute = %s;"
            cursor.execute(sql, (asin, attribute))
            return cursor.fetchall()
    except Exception as e:
        logger.error(f"Error fetching attribute statistics: {e}")
        return []
    finally:
        conn.close()


def save_report_to_database(report):
    """
    report是一个列表，每个元素是个tuple:
    (asin, product_tag_id, col, classification_statistics_json, insights, created_date, total_reviews, time_period)
    """
    if not report:
        return
    conn = get_connection()
    try:
        with conn.cursor() as cursor:
            for r in report:
                asin, product_tag_id, col, classification_stats, insights, created_date, total_reviews, time_period = r
                
                delete_sql = """
                DELETE FROM amazon_review_attribute_statistics 
                WHERE asin = %s AND attribute = %s
            """
                cursor.execute(delete_sql, (asin, col))
                
                
                sql = """
                INSERT INTO amazon_review_analysis (asin, tag_id, chapter_title, classification_statistics, insights, created_date, total_reviews, time_period)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE
                    classification_statistics = VALUES(classification_statistics),
                    insights = VALUES(insights),
                    created_date = VALUES(created_date),
                    total_reviews = VALUES(total_reviews),
                    time_period = VALUES(time_period);
                """
                cursor.execute(sql, (
                    asin, product_tag_id, col, classification_stats, insights, created_date, total_reviews,
                    time_period))
        conn.commit()
    except Exception as e:
        conn.rollback()
        logger.error(f"Error saving report: {e}")
    finally:
        conn.close()


def is_asin_in_database(asin):
    conn = get_connection()
    try:
        with conn.cursor() as cursor:
            query_sql = """
                SELECT COUNT(*) 
                FROM amazon_review_analysis 
                WHERE asin = %s
            """
            cursor.execute(query_sql, (asin,))
            result = cursor.fetchone()
            return result[0] > 0
    except Exception as e:
        logger.error(f"Error checking ASIN in DB: {e}")
        return False
    finally:
        conn.close()


def save_asin_info_to_database(product_data):
    """
    Save ASIN information to database with proper field validation and default values.
    This function ensures all required fields are present and have valid non-null values.
    """
    try:
        connection = pymysql.connect(**DB_CONFIG)
        cursor = connection.cursor()
        
        # Create a safe copy of the data for database operations
        db_data = product_data.copy()
        
        # Field mapping and validation
        # Map current_price to price if needed
        if 'current_price' in db_data and 'price' not in db_data:
            db_data['price'] = db_data['current_price']
        
        # Ensure all required fields have non-null values
        field_defaults = {
            'asin': '',  # Should never be empty, but just in case
            'tag_id': 0,
            'brand': 'Unknown',
            'title': 'No Title Available',
            'price': 0.0,
            'bullet_points': '',
            'main_image_url': '',
            'product_details': '{}',
            'country': 'US',
            'ratings_count': 0,
            'star': 0.0
        }
        
        # Apply defaults for any missing or None fields
        for field, default_value in field_defaults.items():
            if field not in db_data or db_data[field] is None:
                db_data[field] = default_value
                logger.debug(f"Applied default value for field '{field}': {default_value}")
        
        # Convert product_details dictionary to JSON string if it's a dictionary
        if isinstance(db_data['product_details'], dict):
            db_data['product_details'] = json.dumps(db_data['product_details'], ensure_ascii=False)
        elif not isinstance(db_data['product_details'], str):
            db_data['product_details'] = '{}'
        
        # Validate essential fields
        if not db_data['asin']:
            raise ValueError("ASIN cannot be empty")
        
        # Adjusted SQL query to use ON DUPLICATE KEY UPDATE for existing records
        query = ("""
            INSERT INTO amazon_scraped_product_overview
            (asin, tag_id, brand, title, price, bullet_points, main_image_url, product_details, country, ratings_count, star)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            ON DUPLICATE KEY UPDATE
            tag_id=VALUES(tag_id),
            brand=VALUES(brand),
            title=VALUES(title),
            price=VALUES(price),
            bullet_points=VALUES(bullet_points),
            main_image_url=VALUES(main_image_url),
            product_details=VALUES(product_details),
            ratings_count=VALUES(ratings_count),
            star=VALUES(star)
        """)
        
        cursor.execute(query, (
            db_data['asin'],
            db_data['tag_id'],
            db_data['brand'],
            db_data['title'],
            db_data['price'],
            db_data['bullet_points'],
            db_data['main_image_url'],
            db_data['product_details'],
            db_data['country'],
            db_data['ratings_count'],
            db_data['star'],
        ))
        connection.commit()
        logger.info(f"Successfully saved product data for ASIN: {db_data['asin']} (price: {db_data['price']}, star: {db_data['star']})")
        return True
    except Exception as e:
        logger.error(f"Error saving ASIN info to database: {e}", exc_info=True)
        if 'connection' in locals() and connection:
            connection.rollback()
        return False
    finally:
        if 'cursor' in locals() and cursor:
            cursor.close()
        if 'connection' in locals() and connection:
            connection.close()


def add_task(category, asins, complete_task_link, country):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO amazon_review_tasks (category, asins, complete_task_link, country, status) VALUES (%s, %s, %s, %s, %s)",
        (category, json.dumps(asins), complete_task_link, country, 'pending')
    )
    conn.commit()
    cursor.close()  
    conn.close()


def get_next_task_by_status(status, next_status):
    conn = get_connection()
    cursor = conn.cursor(pymysql.cursors.DictCursor)
    cursor.execute("SELECT * FROM amazon_review_tasks WHERE status = %s ORDER BY id LIMIT 1", (status,))
    task = cursor.fetchone()
    if task:
        task_status = next_status + ' in_progress'
        cursor.execute("UPDATE amazon_review_tasks SET status=%s WHERE id=%s", (task_status, task['id'],))
        conn.commit()
    cursor.close()
    conn.close()
    return task


def update_task_status(task_id, new_status):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE amazon_review_tasks SET status=%s WHERE id=%s", (new_status, task_id))
    conn.commit()
    cursor.close()
    conn.close()


def fail_task(task_id):
    update_task_status(task_id, 'failed')


def update_reviews_tag_ids(tag_id, asins):
    """Update tag_id of existing reviews in amazon_scraped_reviews for the specified ASINs.

    Parameters:
    - product_category: The category or tag identifier for which reviews should be updated.
    - asins: List of ASIN strings whose reviews' tag_id need to be updated.
    """
    if not asins:
        return  # Nothing to update

    # Resolve the latest tag_id for the provided category (handles both tag names and numeric IDs)

    # Prepare SQL placeholders for the IN clause
    placeholders = ','.join(['%s'] * len(asins))
    query = f"UPDATE amazon_scraped_reviews SET tag_id = %s WHERE asin IN ({placeholders})"

    # Build the parameters list (tag_id followed by all ASINs)
    params = [tag_id] + list(asins)

    conn = get_connection()
    cur = conn.cursor()
    cur.execute(query, params)
    conn.commit()
    cur.close()
    conn.close()
