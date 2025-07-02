from datetime import datetime
import hashlib
import re


def extract_date(reviewed_str):
    """
    Extract date from review strings in different country formats.
    Examples:
    - "Reviewed in the United States on January 15, 2025"
    - "Reviewed in Germany on 27 February 2025"
    - "Reviewed in France on 3 mars 2025" (March in French)
    - "Reviewed in Italy on 10 aprile 2025" (April in Italian)
    
    Returns date in YYYY-MM-DD format or None if no date found.
    """
    if not reviewed_str:
        return None
    
    # Extract the part after "on" which should contain the date
    on_parts = reviewed_str.split(' on ')
    if len(on_parts) < 2:
        return None
    
    date_part = on_parts[1].strip()
    
    # Try different date patterns
    patterns = [
        # US format: Month Day, Year (January 15, 2025)
        (r'(\w+)\s(\d{1,2}),\s(\d{4})', '%B %d %Y'),
        # European format: Day Month Year (27 February 2025)
        (r'(\d{1,2})\s(\w+)\s(\d{4})', '%d %B %Y'),
        # Other formats with month abbreviations
        (r'(\d{1,2})\s(\w{3,})\s(\d{4})', '%d %B %Y'),
    ]
    
    for pattern, date_format in patterns:
        match = re.search(pattern, date_part)
        if match:
            try:
                if len(match.groups()) == 3:
                    # For US format: Month Day, Year
                    if ',' in date_part:
                        date_str = f"{match.group(1)} {match.group(2)} {match.group(3)}"
                    # For European format: Day Month Year
                    else:
                        date_str = f"{match.group(1)} {match.group(2)} {match.group(3)}"
                    
                    # Handle month names in different languages
                    month_mappings = {
                        # English
                        'january': 'January', 'february': 'February', 'march': 'March', 'april': 'April',
                        'may': 'May', 'june': 'June', 'july': 'July', 'august': 'August',
                        'september': 'September', 'october': 'October', 'november': 'November', 'december': 'December',
                        # German
                        'januar': 'January', 'februar': 'February', 'märz': 'March', 'april': 'April',
                        'mai': 'May', 'juni': 'June', 'juli': 'July', 'august': 'August',
                        'september': 'September', 'oktober': 'October', 'november': 'November', 'dezember': 'December',
                        # French
                        'janvier': 'January', 'février': 'February', 'mars': 'March', 'avril': 'April',
                        'mai': 'May', 'juin': 'June', 'juillet': 'July', 'août': 'August',
                        'septembre': 'September', 'octobre': 'October', 'novembre': 'November', 'décembre': 'December',
                        # Italian
                        'gennaio': 'January', 'febbraio': 'February', 'marzo': 'March', 'aprile': 'April',
                        'maggio': 'May', 'giugno': 'June', 'luglio': 'July', 'agosto': 'August',
                        'settembre': 'September', 'ottobre': 'October', 'novembre': 'November', 'dicembre': 'December',
                        # Spanish
                        'enero': 'January', 'febrero': 'February', 'marzo': 'March', 'abril': 'April',
                        'mayo': 'May', 'junio': 'June', 'julio': 'July', 'agosto': 'August',
                        'septiembre': 'September', 'octubre': 'October', 'noviembre': 'November', 'diciembre': 'December'
                    }
                    
                    # Replace non-English month names with English equivalents
                    for month_part in date_str.split():
                        lower_month = month_part.lower()
                        if lower_month in month_mappings:
                            date_str = date_str.replace(month_part, month_mappings[lower_month])
                    
                    # Parse the date
                    parsed_date = datetime.strptime(date_str, date_format)
                    return parsed_date.strftime('%Y-%m-%d')
            except ValueError:
                # If this format fails, try the next one
                continue
    
    # If all patterns fail, try a more generic approach
    try:
        # Extract any 4-digit year
        year_match = re.search(r'\b(\d{4})\b', date_part)
        if year_match:
            year = year_match.group(1)
            # Remove the year from the string to simplify further parsing
            remaining = date_part.replace(year, '').strip().strip(',').strip()
            
            # Try to find a day number (1-31)
            day_match = re.search(r'\b(\d{1,2})\b', remaining)
            if day_match:
                day = day_match.group(1).zfill(2)  # Pad with leading zero if needed
                # What remains should be the month
                month_str = remaining.replace(day_match.group(1), '').strip().strip(',').strip()
                
                # Try to determine the month
                for i, month_names in enumerate([
                    ['january', 'jan'],  # English
                    ['february', 'feb'],
                    ['march', 'mar'],
                    ['april', 'apr'],
                    ['may'],
                    ['june', 'jun'],
                    ['july', 'jul'],
                    ['august', 'aug'],
                    ['september', 'sep'],
                    ['october', 'oct'],
                    ['november', 'nov'],
                    ['december', 'dec'],
                    # Add month names in other languages
                    ['januar', 'jan'],  # German
                    ['februar', 'feb'],
                    ['märz', 'mar'],
                    ['april', 'apr'],
                    ['mai'],
                    ['juni', 'jun'],
                    ['juli', 'jul'],
                    ['august', 'aug'],
                    ['september', 'sep'],
                    ['oktober', 'okt'],
                    ['november', 'nov'],
                    ['dezember', 'dez'],
                    ['janvier', 'jan'],  # French
                    ['février', 'fév'],
                    ['mars'],
                    ['avril', 'avr'],
                    ['mai'],
                    ['juin'],
                    ['juillet', 'juil'],
                    ['août', 'aou'],
                    ['septembre', 'sep'],
                    ['octobre', 'oct'],
                    ['novembre', 'nov'],
                    ['décembre', 'déc'],
                    ['gennaio', 'gen'],  # Italian
                    ['febbraio', 'feb'],
                    ['marzo', 'mar'],
                    ['aprile', 'apr'],
                    ['maggio', 'mag'],
                    ['giugno', 'giu'],
                    ['luglio', 'lug'],
                    ['agosto', 'ago'],
                    ['settembre', 'set'],
                    ['ottobre', 'ott'],
                    ['novembre', 'nov'],
                    ['dicembre', 'dic'],
                    ['enero', 'ene'],  # Spanish
                    ['febrero', 'feb'],
                    ['marzo', 'mar'],
                    ['abril', 'abr'],
                    ['mayo', 'may'],
                    ['junio', 'jun'],
                    ['julio', 'jul'],
                    ['agosto', 'ago'],
                    ['septiembre', 'sep'],
                    ['octubre', 'oct'],
                    ['noviembre', 'nov'],
                    ['diciembre', 'dic']
                ]):
                    month_index = (i % 12) + 1  # Calculate the month number (1-12)
                    if any(name in month_str.lower() for name in month_names):
                        month = str(month_index).zfill(2)  # Pad with leading zero if needed
                        return f"{year}-{month}-{day}"
    except Exception as e:
        print(f"Error parsing date '{date_part}': {e}")
    
    return None


def generate_hash(asin, reviewer, title):
    return hashlib.md5((asin + reviewer + title).encode('utf-8')).hexdigest()


def process_data(df):
    # df['date'] = df['date'].str.extract('on (.*)')  # extract the date
    # df['date'] = pd.to_datetime(df['date'], errors='coerce')  # convert the string to datetime
    df['total_reviews'] = df.groupby('asin')['asin'].transform('count')
    # df['time_period'] = df['date'].dt.to_period('Q').astype(str).str.replace('-', '')
    df['parent'] = False
    df = df.sort_values(by='date', ascending=True)  # sort by Date in descending order

    return df


