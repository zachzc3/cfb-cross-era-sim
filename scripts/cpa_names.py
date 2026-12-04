"""Match College Poll Archive team names to the site's team ids (used by build_polls.py and build_apweeks.py)."""
def team_ids(H):
    ID = {}
    for k, v in H['teams'].items():
        if v[4] or v[0] not in ID: ID[v[0]] = k
    return ID

ALIAS = {'Miami (FL)': 'Miami', 'Miami (OH)': 'Miami (OH)', 'Southern California': 'USC', 'Mississippi': 'Ole Miss',
         'Louisiana State': 'LSU', 'Brigham Young': 'BYU', 'Texas Christian': 'TCU', 'Southern Methodist': 'SMU',
         'Central Florida': 'UCF', 'Pittsburgh': 'Pittsburgh', 'Hawaii': "Hawai'i", 'San Jose State': 'San José State',
         'Penn': 'Pennsylvania', 'Detroit': 'Detroit Mercy', 'Mississippi State': 'Mississippi State',
         'North Carolina State': 'NC State', 'NC State': 'NC State', 'Louisiana-Lafayette': 'Louisiana', 'UL Lafayette': 'Louisiana',
         'Louisiana-Monroe': 'UL Monroe', 'Texas-El Paso': 'UTEP', 'Texas-San Antonio': 'UTSA', 'Nevada-Las Vegas': 'UNLV',
         'Southern Mississippi': 'Southern Miss', 'Connecticut': 'UConn', 'Massachusetts': 'Massachusetts',
         'Alabama-Birmingham': 'UAB', 'Appalachian State': 'App State', 'Bowling Green State': 'Bowling Green',
         'William & Mary': 'William & Mary', 'Virginia Military Institute': 'VMI', 'Holy Cross': 'Holy Cross',
         'Carnegie Tech': 'Carnegie Mellon', 'Saint Mary\'s (CA)': "Saint Mary's", 'St. Mary\'s (CA)': "Saint Mary's",
         'Tulsa': 'Tulsa', 'Washington State': 'Washington State', 'Sam Houston': 'Sam Houston', 'Coastal Carolina': 'Coastal Carolina'}
