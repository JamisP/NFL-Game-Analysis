import math
# approximate home stadium coordinates by team abbreviation (nflverse codes, incl. relocated franchises)
TEAM_LL = {
 'ARI': (33.528, -112.263), 'ATL': (33.755, -84.401), 'BAL': (39.278, -76.623), 'BUF': (42.774, -78.787),
 'CAR': (35.226, -80.853), 'CHI': (41.862, -87.617), 'CIN': (39.095, -84.516), 'CLE': (41.506, -81.700),
 'DAL': (32.748, -97.093), 'DEN': (39.744, -105.020), 'DET': (42.340, -83.046), 'GB': (44.501, -88.062),
 'HOU': (29.685, -95.411), 'IND': (39.760, -86.164), 'JAX': (30.324, -81.637), 'KC': (39.049, -94.484),
 'LA': (33.953, -118.339), 'STL': (38.633, -90.188), 'LAC': (33.953, -118.339), 'SD': (32.783, -117.120),
 'LV': (36.091, -115.184), 'OAK': (37.752, -122.201), 'MIA': (25.958, -80.239), 'MIN': (44.974, -93.258),
 'NE': (42.091, -71.264), 'NO': (29.951, -90.081), 'NYG': (40.814, -74.074), 'NYJ': (40.814, -74.074),
 'PHI': (39.901, -75.168), 'PIT': (40.447, -80.016), 'SEA': (47.595, -122.332), 'SF': (37.403, -121.970),
 'TB': (27.976, -82.503), 'TEN': (36.166, -86.771), 'WAS': (38.908, -76.865),
}
TEAM_TZ = {t: (-8 if ll[1] < -114 else -7 if ll[1] < -102 else -6 if ll[1] < -84.5 else -5) for t, ll in TEAM_LL.items()}
TEAM_TZ.update({'ARI': -7, 'DEN': -7, 'DET': -5, 'IND': -5, 'ATL': -5, 'TB': -5, 'MIA': -5, 'JAX': -5, 'CIN': -5, 'CLE': -5})
NEUTRAL_LL = {  # by keyword in stadium name
 'Wembley': (51.556, -0.280), 'Twickenham': (51.456, -0.341), 'Tottenham': (51.604, -0.066), 'Azteca': (19.303, -99.150),
 'Banorte': (19.303, -99.150), 'Allianz': (48.219, 11.625), 'Bayern': (48.219, 11.625), 'Frankfurt': (50.069, 8.645),
 'Deutsche Bank': (50.069, 8.645), 'Corinthians': (-23.545, -46.474), 'Neo Química': (-23.545, -46.474),
 'Bernabeu': (40.453, -3.688), 'Croke': (53.361, -6.251), 'Melbourne': (-37.820, 144.983), 'Maracana': (-22.912, -43.230),
 'Stade de France': (48.924, 2.360), 'Rogers': (43.641, -79.389),
}
def hav(a, b):
    R = 6371.0
    la1, lo1, la2, lo2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * R * math.asin(math.sqrt(h))
def site_ll(home, stadium, neutral):
    if neutral:
        for k, v in NEUTRAL_LL.items():
            if isinstance(stadium, str) and k in stadium:
                return v
    return TEAM_LL.get(home)
