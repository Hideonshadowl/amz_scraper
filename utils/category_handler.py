import re


def handle_gender_category(gender_list):
    merged_stat = {
        "total_samples": 0,
        "key_phrases": {
            "male": {"items": [], "count": 0},
            "female": {"items": [], "count": 0},
            "unknown": {"items": [], "count": 0}
        }
    }

    for gender_info in gender_list:
        gender = gender_info.lower()
        if gender in ["male", "female", "unknown"]:
            merged_stat["total_samples"] += 1
            merged_stat["key_phrases"][gender]["count"] += 1
            merged_stat["key_phrases"][gender]["items"].append(gender)

    # Process items for each gender
    for gender in ["male", "female", "unknown"]:
        merged_stat["key_phrases"][gender]["items"] = list(set(merged_stat["key_phrases"][gender]["items"]))[:3]

    return merged_stat


def handle_age_category(age_list):
    merged_stat = {
        "total_samples": len(age_list),
        "key_phrases": {
            "Young: 19-29": {"items": [], "count": 0},
            "Mid-age Adults: 30-45": {"items": [], "count": 0},
            "Adults: 45-64": {"items": [], "count": 0},
            "Seniors: 65 years and over": {"items": [], "count": 0}
        }
    }

    for age_phrase in age_list:
        category = categorize_age(age_phrase)
        if category != "unknown":
            merged_stat["key_phrases"][category]["count"] += 1
            merged_stat["key_phrases"][category]["items"].append(age_phrase)

    # Optionally, process items for each category to ensure uniqueness and limit size
    for category in merged_stat["key_phrases"]:
        items = merged_stat["key_phrases"][category]["items"]
        merged_stat["key_phrases"][category]["items"] = list(set(items))[:3]  # Adjust as needed

    return merged_stat


def handle_height_category(height_list):
    height_categories = {
        "Very Short: Under 5'0\" (Under 152 cm)": {"items": [], "count": 0},
        "Short: 5'0\" - 5'4\" (152 - 163 cm)": {"items": [], "count": 0},
        "Average: 5'4\" - 5'10\" (163 - 178 cm)": {"items": [], "count": 0},
        "Tall: 5'10\" - 6'3\" (178 - 190 cm)": {"items": [], "count": 0},
        "Very Tall: Over 6'3\" (Over 190 cm)": {"items": [], "count": 0},
        "unknown": {"items": [], "count": 0}
    }

    for item in height_list:
        category = categorize_height(item)
        height_categories[category]["count"] += 1
        height_categories[category]["items"].append(item)

    total_samples = sum(item["count"] for item in height_categories.values())
    # Process items for each height category and calculate ratio
    for category in height_categories:
        height_categories[category]["items"] = list(set(height_categories[category]["items"]))[:3]
        height_categories[category]["ratio"] = round(height_categories[category]["count"] / total_samples,
                                                     2) if total_samples > 0 else 0

    return {"total_samples": total_samples, "key_phrases": height_categories}


def handle_weight_category(weight_list):
    weight_categories = {
        "Very Light: Under 100 lbs (Under 45 kg)": {"items": [], "count": 0},
        "Light: 100 - 149 lbs (45 - 67 kg)": {"items": [], "count": 0},
        "Average: 150 - 199 lbs (68 - 90 kg)": {"items": [], "count": 0},
        "Heavy: 200 - 249 lbs (91 - 113 kg)": {"items": [], "count": 0},
        "Very Heavy: Over 250 lbs (Over 113 kg)": {"items": [], "count": 0},
        "unknown": {"items": [], "count": 0}
    }

    for item in weight_list:
        category = categorize_weight(item)
        weight_categories[category]["count"] += 1
        weight_categories[category]["items"].append(item)

    total_samples = sum(item["count"] for item in weight_categories.values())
    # Process items for each weight category and calculate ratio
    for category in weight_categories:
        weight_categories[category]["items"] = list(set(weight_categories[category]["items"]))[:3]
        weight_categories[category]["ratio"] = round(weight_categories[category]["count"] / total_samples,
                                                     2) if total_samples > 0 else 0

    return {"total_samples": total_samples, "key_phrases": weight_categories}


def categorize_age(age_phrase):
    # Normalize the phrase to lower case for easier comparison
    age_phrase = age_phrase.lower()

    # Check for specific keywords or phrases and categorize accordingly
    if any(keyword in age_phrase for keyword in ['teen', 'college student', 'young']):
        return "Young: 19-29"
    elif any(keyword in age_phrase for keyword in ['30s', 'mid 30\'s', 'over 30 years']):
        return "Mid-age Adults: 30-45"
    elif any(keyword in age_phrase for keyword in ['40+', '50+', '50s', 'not-so-young']):
        return "Adults: 45-64"
    elif any(keyword in age_phrase for keyword in
             ['60 and over', 'senior', 'elderly', 'old', 'retired', 'late senior', 'seniors', '90+']):
        return "Seniors: 65 years and over"

    # Extract numbers from the phrase and categorize based on the first number found
    numbers = [int(num) for num in re.findall(r'\d+', age_phrase)]
    if numbers:
        age = numbers[0]
        if age < 20:
            return "Young: 19-29"
        elif 20 <= age <= 29:
            return "Young: 19-29"
        elif 30 <= age <= 45:
            return "Mid-age Adults: 30-45"
        elif 46 <= age <= 64:
            return "Adults: 45-64"
        elif age >= 65:
            return "Seniors: 65 years and over"

    return "unknown"


def parse_height(height_phrase):
    # Convert height to inches or centimeters and return the value
    # This is a simplified parser and might need adjustments for various formats

    # Check for feet and inches (e.g., 5'10")
    match = re.match(r"(\d+)'(\d+)", height_phrase)
    if match:
        feet, inches = map(int, match.groups())
        return feet * 12 + inches

    # Check for inches only (e.g., "72 inches")
    match = re.match(r"(\d+) inches", height_phrase, re.IGNORECASE)
    if match:
        return int(match.group(1))

    # Add more parsing rules if necessary

    # Default return None for unknown formats
    return None


def categorize_height(height_phrase):
    height_in_inches = parse_height(height_phrase)
    if height_in_inches is None:
        return "unknown"

    if height_in_inches < 60:  # Under 5'0"
        return "Very Short: Under 5'0\" (Under 152 cm)"
    elif 60 <= height_in_inches <= 64:
        return "Short: 5'0\" - 5'4\" (152 - 163 cm)"
    elif 65 <= height_in_inches <= 70:
        return "Average: 5'4\" - 5'10\" (163 - 178 cm)"
    elif 71 <= height_in_inches <= 75:
        return "Tall: 5'10\" - 6'3\" (178 - 190 cm)"
    else:
        return "Very Tall: Over 6'3\" (Over 190 cm)"


def categorize_weight(weight_phrase):
    # Extract the numeric weight value from the phrase
    numbers = [int(num) for num in re.findall(r'\d+', weight_phrase)]

    if not numbers:
        return "unknown"

    weight = numbers[0]

    if weight < 100:
        return "Very Light: Under 100 lbs (Under 45 kg)"
    elif 100 <= weight <= 149:
        return "Light: 100 - 149 lbs (45 - 67 kg)"
    elif 150 <= weight <= 199:
        return "Average: 150 - 199 lbs (68 - 90 kg)"
    elif 200 <= weight <= 249:
        return "Heavy: 200 - 249 lbs (91 - 113 kg)"
    else:
        return "Very Heavy: Over 250 lbs (Over 113 kg)"


def group_phrases_by_gender(key_phrases, aspects_data):
    # Initialize gender groups with provided key phrases plus gender categories
    groups = {key_phrase: [] for key_phrase in key_phrases}
    groups.update({"Male": [], "Female": [], "Other": []})

    # Define simple keyword associations for gender categorization with regex for whole word matching
    gender_keywords = {
        "Male": [r"\bhe\b", r"\bhis\b", r"\bman\b", r"\bmale\b", r"\bboy\b"],
        "Female": [r"\bshe\b", r"\bher\b", r"\bwoman\b", r"\bfemale\b", r"\bgirl\b"]
    }

    for aspect_data in aspects_data:
        data = aspect_data['aspect']

        # Initialize flag to identify if the aspect_data has been categorized
        categorized = False

        for gender, keywords in gender_keywords.items():
            # Check each keyword with word boundary regex in the aspect data
            if any(re.search(keyword, data.lower()) for keyword in keywords):
                groups[gender].append(aspect_data)
                categorized = True
                break  # Break after the first match to avoid double categorization

        # If the data wasn't categorized into Male or Female, it goes into Other
        if not categorized:
            groups["Other"].append(aspect_data)

    return groups


def group_phrases_by_age(key_phrases, aspects_data):
    # Initialize all possible age groups
    groups = {key_phrase: [] for key_phrase in key_phrases}
    groups.update({"0~20": [], "20~40": [], "40~60": [], "60~80": [], ">80": []})

    for aspect_data in aspects_data:
        data = aspect_data['aspect']
        # Ensure we find digits in the aspect data
        if not re.search(r'\d', data):
            continue

        # Extract the first occurrence of numbers and convert to int
        age_match = re.search(r'\d+', data)
        if age_match:
            age = int(age_match.group())

            # Compare and group by age range
            if age < 20:
                groups["0~20"].append(aspect_data)
            elif age < 40:
                groups["20~40"].append(aspect_data)
            elif age < 60:
                groups["40~60"].append(aspect_data)
            elif age < 80:
                groups["60~80"].append(aspect_data)
            else:
                groups[">80"].append(aspect_data)
    return groups


def group_phrases_by_weight(key_phrases, aspects_data):
    # Initialize all possible weight groups
    groups = {key_phrase: [] for key_phrase in key_phrases}
    groups.update({"<100": [], "100~150": [], "150~200": [], "200~250": [], "250~300": [], ">300": []})

    for aspect_data in aspects_data:
        data = aspect_data['aspect']
        # Ensure we find digits in the aspect data
        if not re.search(r'\d', data):
            continue

        # Extract the first occurrence of numbers and convert to int
        weight_match = re.search(r'\d+', data)
        if weight_match:
            weight = int(weight_match.group())

            # Compare and group by weight range
            if weight < 100:
                groups["<100"].append(aspect_data)
            elif weight < 150:
                groups["100~150"].append(aspect_data)
            elif weight < 200:
                groups["150~200"].append(aspect_data)
            elif weight < 250:
                groups["200~250"].append(aspect_data)
            elif weight < 300:
                groups["250~300"].append(aspect_data)
            else:
                groups[">300"].append(aspect_data)
    return groups


def group_phrases_by_height(key_phrases, aspects_data):
    # Assume parse_height is defined elsewhere and correctly parses the height
    # Initialize all possible height groups
    groups = {key_phrase: [] for key_phrase in key_phrases}
    groups.update({"<5'": [], "5'~5'5": [], "5'5~5'10": [], "5'10~6'": [], "6'~6'5": [], ">6'5": []})

    for aspect_data in aspects_data:
        # Here, we simulate the parse_height functionality
        # Assuming aspect_data is a dictionary with 'aspect' key containing the height as a string
        height = parse_height(aspect_data['aspect'])  # This function needs to be defined

        if height is None:
            continue

        height = float(height) / 12  # Convert height to feet

        # Compare and group by height range
        if height < 5:
            groups["<5'"].append(aspect_data)
        elif height < 5.5:
            groups["5'~5'5"].append(aspect_data)
        elif height < 6:
            groups["5'5~5'10"].append(aspect_data)  # Adjusted range to avoid the gap between 5.5 and 5.10
        elif height < 6.5:
            groups["6'~6'5"].append(aspect_data)
        else:
            groups[">6'5"].append(aspect_data)
    return groups
