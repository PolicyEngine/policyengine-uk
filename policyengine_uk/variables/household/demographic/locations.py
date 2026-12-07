from policyengine_uk.model_api import *


class BRMAName(Enum):
    ASHFORD = "Ashford"
    AYLESBURY = "Aylesbury"
    BARNSLEY = "Barnsley"
    BARROW_IN_FURNESS = "Barrow-in-Furness"
    BASINGSTOKE = "Basingstoke"
    BATH = "Bath"
    BEDFORD = "Bedford"
    BIRMINGHAM = "Birmingham"
    BLACK_COUNTRY = "Black Country"
    BLACKWATER_VALLEY = "Blackwater Valley"
    BOLTON_AND_BURY = "Bolton and Bury"
    BOURNEMOUTH = "Bournemouth"
    BRADFORD_SOUTH_DALES = "Bradford & South Dales"
    BRIGHTON_AND_HOVE = "Brighton and Hove"
    BRISTOL = "Bristol"
    BURY_ST_EDMUNDS = "Bury St Edmunds"
    CAMBRIDGE = "Cambridge"
    CANTERBURY = "Canterbury"
    CENTRAL_GREATER_MANCHESTER = "Central Greater Manchester"
    CENTRAL_LANCS = "Central Lancs"
    CENTRAL_LONDON = "Central London"
    CENTRAL_NORFOLK_NORWICH = "Central Norfolk & Norwich"
    CHELMSFORD = "Chelmsford"
    CHELTENHAM = "Cheltenham"
    CHERWELL_VALLEY = "Cherwell Valley"
    CHESTERFIELD = "Chesterfield"
    CHICHESTER = "Chichester"
    CHILTERNS = "Chilterns"
    COLCHESTER = "Colchester"
    COVENTRY = "Coventry"
    CRAWLEY_REIGATE = "Crawley & Reigate"
    DARLINGTON = "Darlington"
    DERBY = "Derby"
    DONCASTER = "Doncaster"
    DOVER_SHEPWAY = "Dover-Shepway"
    DURHAM = "Durham"
    EAST_CHESHIRE = "East Cheshire"
    EAST_LANCS = "East Lancs"
    EAST_THAMES_VALLEY = "East Thames Valley"
    EASTBOURNE = "Eastbourne"
    EASTERN_STAFFORDSHIRE = "Eastern Staffordshire"
    EXETER = "Exeter"
    FYLDE_COAST = "Fylde Coast"
    GLOUCESTER = "Gloucester"
    GRANTHAM_NEWARK = "Grantham & Newark"
    GREATER_LIVERPOOL = "Greater Liverpool"
    GRIMSBY = "Grimsby"
    GUILDFORD = "Guildford"
    HALIFAX = "Halifax"
    HARLOW_STORTFORD = "Harlow & Stortford"
    HARROGATE = "Harrogate"
    HEREFORDSHIRE = "Herefordshire"
    HIGH_WEALD = "High Weald"
    HULL_EAST_RIDING = "Hull & East Riding"
    HUNTINGDON = "Huntingdon"
    INNER_EAST_LONDON = "Inner East London"
    INNER_NORTH_LONDON = "Inner North London"
    INNER_SOUTH_EAST_LONDON = "Inner South East London"
    INNER_SOUTH_WEST_LONDON = "Inner South West London"
    INNER_WEST_LONDON = "Inner West London"
    IPSWICH = "Ipswich"
    ISLE_OF_WIGHT = "Isle of Wight"
    KENDAL = "Kendal"
    KERNOW_WEST = "Kernow West"
    KINGS_LYNN = "Kings Lynn"
    KIRKLEES = "Kirklees"
    LANCASTER = "Lancaster"
    LEEDS = "Leeds"
    LEICESTER = "Leicester"
    LINCOLN = "Lincoln"
    LINCOLNSHIRE_FENS = "Lincolnshire Fens"
    LOWESTOFT_GREAT_YARMOUTH = "Lowestoft & Great Yarmouth"
    LUTON = "Luton"
    MAIDSTONE = "Maidstone"
    MEDWAY_SWALE = "Medway & Swale"
    MENDIP = "Mendip"
    MID_EAST_DEVON = "Mid & East Devon"
    MID_WEST_DORSET = "Mid & West Dorset"
    MID_STAFFS = "Mid Staffs"
    MILTON_KEYNES = "Milton Keynes"
    NEWBURY = "Newbury"
    NORTH_CHESHIRE = "North Cheshire"
    NORTH_CORNWALL_DEVON_BORDERS = "North Cornwall & Devon Borders"
    NORTH_CUMBRIA = "North Cumbria"
    NORTH_DEVON = "North Devon"
    NORTH_NOTTINGHAM = "North Nottingham"
    NORTH_WEST_KENT = "North West Kent"
    NORTH_WEST_LONDON = "North West London"
    NORTHAMPTON = "Northampton"
    NORTHANTS_CENTRAL = "Northants Central"
    NORTHUMBERLAND = "Northumberland"
    NOTTINGHAM = "Nottingham"
    OLDHAM_ROCHDALE = "Oldham & Rochdale"
    OUTER_EAST_LONDON = "Outer East London"
    OUTER_NORTH_EAST_LONDON = "Outer North East London"
    OUTER_NORTH_LONDON = "Outer North London"
    OUTER_SOUTH_EAST_LONDON = "Outer South East London"
    OUTER_SOUTH_LONDON = "Outer South London"
    OUTER_SOUTH_WEST_LONDON = "Outer South West London"
    OUTER_WEST_LONDON = "Outer West London"
    OXFORD = "Oxford"
    PEAKS_DALES = "Peaks & Dales"
    PETERBOROUGH = "Peterborough"
    PLYMOUTH = "Plymouth"
    PORTSMOUTH = "Portsmouth"
    READING = "Reading"
    RICHMOND_HAMBLETON = "Richmond & Hambleton"
    ROTHERHAM = "Rotherham"
    RUGBY_EAST = "Rugby & East"
    SALISBURY = "Salisbury"
    SCARBOROUGH = "Scarborough"
    SCUNTHORPE = "Scunthorpe"
    SHEFFIELD = "Sheffield"
    SHROPSHIRE = "Shropshire"
    SOLIHULL = "Solihull"
    SOUTH_CHESHIRE = "South Cheshire"
    SOUTH_DEVON = "South Devon"
    SOUTH_EAST_HERTS = "South East Herts"
    SOUTH_WEST_ESSEX = "South West Essex"
    SOUTH_WEST_HERTS = "South West Herts"
    SOUTHAMPTON = "Southampton"
    SOUTHEND = "Southend"
    SOUTHERN_GREATER_MANCHESTER = "Southern Greater Manchester"
    SOUTHPORT = "Southport"
    ST_HELENS = "St Helens"
    STAFFORDSHIRE_NORTH = "Staffordshire North"
    STEVENAGE_NORTH_HERTS = "Stevenage & North Herts"
    SUNDERLAND = "Sunderland"
    SUSSEX_EAST = "Sussex East"
    SWINDON = "Swindon"
    TAMESIDE_GLOSSOP = "Tameside & Glossop"
    TAUNTON_WEST_SOMERSET = "Taunton & West Somerset"
    TEESSIDE = "Teesside"
    THANET = "Thanet"
    TYNESIDE = "Tyneside"
    WAKEFIELD = "Wakefield"
    WALTON = "Walton"
    WARWICKSHIRE_SOUTH = "Warwickshire South"
    WEST_CHESHIRE = "West Cheshire"
    WEST_CUMBRIA = "West Cumbria"
    WEST_PENNINE = "West Pennine"
    WEST_WILTSHIRE = "West Wiltshire"
    WESTON_S_MARE = "Weston-S-Mare"
    WIGAN = "Wigan"
    WINCHESTER = "Winchester"
    WIRRAL = "Wirral"
    WOLDS_AND_COAST = "Wolds and Coast"
    WORCESTER_NORTH = "Worcester North"
    WORCESTER_SOUTH = "Worcester South"
    WORTHING = "Worthing"
    YEOVIL = "Yeovil"
    YORK = "York"
    # Northern Ireland
    BELFAST = "Belfast"
    LOUGH_NEAGH_LOWER = "Lough Neagh Lower"
    LOUGH_NEAGH_UPPER = "Lough Neagh Upper"
    NORTH_NI = "North (NI)"
    NORTH_WEST_NI = "North West (NI)"
    SOUTH_NI = "South (NI)"
    SOUTH_EAST_NI = "South East (NI)"
    SOUTH_WEST_NI = "South West (NI)"
    # Scotland
    ABERDEEN_AND_SHIRE = "Aberdeen and Shire"
    ARGYLL_AND_BUTE = "Argyll and Bute"
    AYRSHIRES = "Ayrshires"
    DUMFRIES_AND_GALLOWAY = "Dumfries and Galloway"
    DUNDEE_AND_ANGUS = "Dundee and Angus"
    EAST_DUNBARTONSHIRE = "East Dunbartonshire"
    FIFE = "Fife"
    FORTH_VALLEY = "Forth Valley"
    GREATER_GLASGOW = "Greater Glasgow"
    HIGHLAND_AND_ISLANDS = "Highland and Islands"
    LOTHIAN = "Lothian"
    NORTH_LANARKSHIRE = "North Lanarkshire"
    PERTH_AND_KINROSS = "Perth and Kinross"
    RENFREWSHIRE_AND_INVERCLYDE = "Renfrewshire and Inverclyde"
    SCOTTISH_BORDERS = "Scottish Borders"
    SOUTH_LANARKSHIRE = "South Lanarkshire"
    WEST_DUNBARTONSHIRE = "West Dunbartonshire"
    WEST_LOTHIAN = "West Lothian"
    # Wales
    BLAENAU_GWENT = "Blaenau Gwent"
    BRECON_AND_RADNOR = "Brecon and Radnor"
    BRIDGEND = "Bridgend"
    CAERPHILLY = "Caerphilly"
    CARDIFF = "Cardiff"
    CARMARTHENSHIRE = "Carmarthenshire"
    CEREDIGION = "Ceredigion"
    FLINTSHIRE = "Flintshire"
    MERTHYR_CYNON = "Merthyr Cynon"
    MONMOUTHSHIRE = "Monmouthshire"
    NEATH_PORT_TALBOT = "Neath Port Talbot"
    NEWPORT = "Newport"
    NORTH_CLWYD = "North Clwyd"
    NORTH_POWYS = "North Powys"
    NORTH_WEST_WALES = "North West Wales"
    PEMBROKESHIRE = "Pembrokeshire"
    SOUTH_GWYNEDD = "South Gwynedd"
    SWANSEA = "Swansea"
    TAFF_RHONDDA = "Taff Rhondda"
    TORFAEN = "Torfaen"
    VALE_OF_GLAMORGAN = "Vale of Glamorgan"
    WREXHAM = "Wrexham"


class LocalAuthority(Enum):
    ABERDEEN_CITY = "Aberdeen City"
    ABERDEENSHIRE = "Aberdeenshire"
    ADUR = "Adur"
    ALLERDALE = "Allerdale"
    AMBER_VALLEY = "Amber Valley"
    ANGUS = "Angus"
    ANTRIM_AND_NEWTOWNABBEY = "Antrim and Newtownabbey"
    ARDS_AND_NORTH_DOWN = "Ards and North Down"
    ARGYLL_AND_BUTE = "Argyll and Bute"
    ARMAGH_CITY_BANBRIDGE_AND_CRAIGAVON = "Armagh City, Banbridge and Craigavon"
    ARUN = "Arun"
    ASHFIELD = "Ashfield"
    ASHFORD = "Ashford"
    BABERGH = "Babergh"
    BARKING_AND_DAGENHAM = "Barking and Dagenham"
    BARNET = "Barnet"
    BARNSLEY = "Barnsley"
    BARROW_IN_FURNESS = "Barrow-in-Furness"
    BASILDON = "Basildon"
    BASINGSTOKE_AND_DEANE = "Basingstoke and Deane"
    BASSETLAW = "Bassetlaw"
    BATH_AND_NORTH_EAST_SOMERSET = "Bath and North East Somerset"
    BEDFORD = "Bedford"
    BELFAST = "Belfast"
    BEXLEY = "Bexley"
    BIRMINGHAM = "Birmingham"
    BLABY = "Blaby"
    BLACKBURN_WITH_DARWEN = "Blackburn with Darwen"
    BLACKPOOL = "Blackpool"
    BLAENAU_GWENT = "Blaenau Gwent"
    BOLSOVER = "Bolsover"
    BOLTON = "Bolton"
    BOSTON = "Boston"
    BOURNEMOUTH_CHRISTCHURCH_AND_POOLE = "Bournemouth, Christchurch and Poole"
    BRACKNELL_FOREST = "Bracknell Forest"
    BRADFORD = "Bradford"
    BRAINTREE = "Braintree"
    BRECKLAND = "Breckland"
    BRENT = "Brent"
    BRENTWOOD = "Brentwood"
    BRIDGEND = "Bridgend"
    BRIGHTON_AND_HOVE = "Brighton and Hove"
    BRISTOL_CITY_OF = "Bristol, City of"
    BROADLAND = "Broadland"
    BROMLEY = "Bromley"
    BROMSGROVE = "Bromsgrove"
    BROXBOURNE = "Broxbourne"
    BROXTOWE = "Broxtowe"
    BUCKINGHAMSHIRE = "Buckinghamshire"
    BURNLEY = "Burnley"
    BURY = "Bury"
    CAERPHILLY = "Caerphilly"
    CALDERDALE = "Calderdale"
    CAMBRIDGE = "Cambridge"
    CAMDEN = "Camden"
    CANNOCK_CHASE = "Cannock Chase"
    CANTERBURY = "Canterbury"
    CARDIFF = "Cardiff"
    CARLISLE = "Carlisle"
    CARMARTHENSHIRE = "Carmarthenshire"
    CASTLE_POINT = "Castle Point"
    CAUSEWAY_COAST_AND_GLENS = "Causeway Coast and Glens"
    CENTRAL_BEDFORDSHIRE = "Central Bedfordshire"
    CEREDIGION = "Ceredigion"
    CHARNWOOD = "Charnwood"
    CHELMSFORD = "Chelmsford"
    CHELTENHAM = "Cheltenham"
    CHERWELL = "Cherwell"
    CHESHIRE_EAST = "Cheshire East"
    CHESHIRE_WEST_AND_CHESTER = "Cheshire West and Chester"
    CHESTERFIELD = "Chesterfield"
    CHICHESTER = "Chichester"
    CHORLEY = "Chorley"
    CITY_OF_EDINBURGH = "City of Edinburgh"
    CITY_OF_LONDON = "City of London"
    CLACKMANNANSHIRE = "Clackmannanshire"
    COLCHESTER = "Colchester"
    CONWY = "Conwy"
    COPELAND = "Copeland"
    CORBY = "Corby"
    CORNWALL = "Cornwall"
    COTSWOLD = "Cotswold"
    COUNTY_DURHAM = "County Durham"
    COVENTRY = "Coventry"
    CRAVEN = "Craven"
    CRAWLEY = "Crawley"
    CROYDON = "Croydon"
    CUMBERLAND = "Cumberland"
    DACORUM = "Dacorum"
    DARLINGTON = "Darlington"
    DARTFORD = "Dartford"
    DAVENTRY = "Daventry"
    DENBIGHSHIRE = "Denbighshire"
    DERBY = "Derby"
    DERBYSHIRE_DALES = "Derbyshire Dales"
    DERRY_CITY_AND_STRABANE = "Derry City and Strabane"
    DONCASTER = "Doncaster"
    DORSET = "Dorset"
    DOVER = "Dover"
    DUDLEY = "Dudley"
    DUMFRIES_AND_GALLOWAY = "Dumfries and Galloway"
    DUNDEE_CITY = "Dundee City"
    EALING = "Ealing"
    EAST_AYRSHIRE = "East Ayrshire"
    EAST_CAMBRIDGESHIRE = "East Cambridgeshire"
    EAST_DEVON = "East Devon"
    EAST_DUNBARTONSHIRE = "East Dunbartonshire"
    EAST_HAMPSHIRE = "East Hampshire"
    EAST_HERTFORDSHIRE = "East Hertfordshire"
    EAST_LINDSEY = "East Lindsey"
    EAST_LOTHIAN = "East Lothian"
    EAST_NORTHAMPTONSHIRE = "East Northamptonshire"
    EAST_RENFREWSHIRE = "East Renfrewshire"
    EAST_RIDING_OF_YORKSHIRE = "East Riding of Yorkshire"
    EAST_STAFFORDSHIRE = "East Staffordshire"
    EAST_SUFFOLK = "East Suffolk"
    EASTBOURNE = "Eastbourne"
    EASTLEIGH = "Eastleigh"
    EDEN = "Eden"
    ELMBRIDGE = "Elmbridge"
    ENFIELD = "Enfield"
    EPPING_FOREST = "Epping Forest"
    EPSOM_AND_EWELL = "Epsom and Ewell"
    EREWASH = "Erewash"
    EXETER = "Exeter"
    FALKIRK = "Falkirk"
    FAREHAM = "Fareham"
    FENLAND = "Fenland"
    FERMANAGH_AND_OMAGH = "Fermanagh and Omagh"
    FIFE = "Fife"
    FLINTSHIRE = "Flintshire"
    FOLKESTONE_AND_HYTHE = "Folkestone and Hythe"
    FOREST_OF_DEAN = "Forest of Dean"
    FYLDE = "Fylde"
    GATESHEAD = "Gateshead"
    GEDLING = "Gedling"
    GLASGOW_CITY = "Glasgow City"
    GLOUCESTER = "Gloucester"
    GOSPORT = "Gosport"
    GRAVESHAM = "Gravesham"
    GREAT_YARMOUTH = "Great Yarmouth"
    GREENWICH = "Greenwich"
    GUILDFORD = "Guildford"
    GWYNEDD = "Gwynedd"
    HACKNEY = "Hackney"
    HALTON = "Halton"
    HAMBLETON = "Hambleton"
    HAMMERSMITH_AND_FULHAM = "Hammersmith and Fulham"
    HARBOROUGH = "Harborough"
    HARINGEY = "Haringey"
    HARLOW = "Harlow"
    HARROGATE = "Harrogate"
    HARROW = "Harrow"
    HART = "Hart"
    HARTLEPOOL = "Hartlepool"
    HASTINGS = "Hastings"
    HAVANT = "Havant"
    HAVERING = "Havering"
    HEREFORDSHIRE_COUNTY_OF = "Herefordshire, County of"
    HERTSMERE = "Hertsmere"
    HIGH_PEAK = "High Peak"
    HIGHLAND = "Highland"
    HILLINGDON = "Hillingdon"
    HINCKLEY_AND_BOSWORTH = "Hinckley and Bosworth"
    HORSHAM = "Horsham"
    HOUNSLOW = "Hounslow"
    HUNTINGDONSHIRE = "Huntingdonshire"
    HYNDBURN = "Hyndburn"
    INVERCLYDE = "Inverclyde"
    IPSWICH = "Ipswich"
    ISLE_OF_ANGLESEY = "Isle of Anglesey"
    ISLE_OF_WIGHT = "Isle of Wight"
    ISLES_OF_SCILLY = "Isles of Scilly"
    ISLINGTON = "Islington"
    KENSINGTON_AND_CHELSEA = "Kensington and Chelsea"
    KETTERING = "Kettering"
    KINGS_LYNN_AND_WEST_NORFOLK = "King's Lynn and West Norfolk"
    KINGSTON_UPON_HULL_CITY_OF = "Kingston upon Hull, City of"
    KINGSTON_UPON_THAMES = "Kingston upon Thames"
    KIRKLEES = "Kirklees"
    KNOWSLEY = "Knowsley"
    LAMBETH = "Lambeth"
    LANCASTER = "Lancaster"
    LEEDS = "Leeds"
    LEICESTER = "Leicester"
    LEWES = "Lewes"
    LEWISHAM = "Lewisham"
    LICHFIELD = "Lichfield"
    LINCOLN = "Lincoln"
    LISBURN_AND_CASTLEREAGH = "Lisburn and Castlereagh"
    LIVERPOOL = "Liverpool"
    LUTON = "Luton"
    MAIDSTONE = "Maidstone"
    MALDON = "Maldon"
    MALVERN_HILLS = "Malvern Hills"
    MANCHESTER = "Manchester"
    MANSFIELD = "Mansfield"
    MEDWAY = "Medway"
    MELTON = "Melton"
    MENDIP = "Mendip"
    MERTHYR_TYDFIL = "Merthyr Tydfil"
    MERTON = "Merton"
    MID_DEVON = "Mid Devon"
    MID_SUFFOLK = "Mid Suffolk"
    MID_SUSSEX = "Mid Sussex"
    MID_ULSTER = "Mid Ulster"
    MID_AND_EAST_ANTRIM = "Mid and East Antrim"
    MIDDLESBROUGH = "Middlesbrough"
    MIDLOTHIAN = "Midlothian"
    MILTON_KEYNES = "Milton Keynes"
    MOLE_VALLEY = "Mole Valley"
    MONMOUTHSHIRE = "Monmouthshire"
    MORAY = "Moray"
    NA_H_EILEANAN_SIAR = "Na h-Eileanan Siar"
    NEATH_PORT_TALBOT = "Neath Port Talbot"
    NEW_FOREST = "New Forest"
    NEWARK_AND_SHERWOOD = "Newark and Sherwood"
    NEWCASTLE_UPON_TYNE = "Newcastle upon Tyne"
    NEWCASTLE_UNDER_LYME = "Newcastle-under-Lyme"
    NEWHAM = "Newham"
    NEWPORT = "Newport"
    NEWRY_MOURNE_AND_DOWN = "Newry, Mourne and Down"
    NORTH_AYRSHIRE = "North Ayrshire"
    NORTH_DEVON = "North Devon"
    NORTH_EAST_DERBYSHIRE = "North East Derbyshire"
    NORTH_EAST_LINCOLNSHIRE = "North East Lincolnshire"
    NORTH_HERTFORDSHIRE = "North Hertfordshire"
    NORTH_KESTEVEN = "North Kesteven"
    NORTH_LANARKSHIRE = "North Lanarkshire"
    NORTH_LINCOLNSHIRE = "North Lincolnshire"
    NORTH_NORFOLK = "North Norfolk"
    NORTH_NORTHAMPTONSHIRE = "North Northamptonshire"
    NORTH_SOMERSET = "North Somerset"
    NORTH_TYNESIDE = "North Tyneside"
    NORTH_WARWICKSHIRE = "North Warwickshire"
    NORTH_WEST_LEICESTERSHIRE = "North West Leicestershire"
    NORTH_YORKSHIRE = "North Yorkshire"
    NORTHAMPTON = "Northampton"
    NORTHUMBERLAND = "Northumberland"
    NORWICH = "Norwich"
    NOTTINGHAM = "Nottingham"
    NUNEATON_AND_BEDWORTH = "Nuneaton and Bedworth"
    OADBY_AND_WIGSTON = "Oadby and Wigston"
    OLDHAM = "Oldham"
    ORKNEY_ISLANDS = "Orkney Islands"
    OXFORD = "Oxford"
    PEMBROKESHIRE = "Pembrokeshire"
    PENDLE = "Pendle"
    PERTH_AND_KINROSS = "Perth and Kinross"
    PETERBOROUGH = "Peterborough"
    PLYMOUTH = "Plymouth"
    PORTSMOUTH = "Portsmouth"
    POWYS = "Powys"
    PRESTON = "Preston"
    READING = "Reading"
    REDBRIDGE = "Redbridge"
    REDCAR_AND_CLEVELAND = "Redcar and Cleveland"
    REDDITCH = "Redditch"
    REIGATE_AND_BANSTEAD = "Reigate and Banstead"
    RENFREWSHIRE = "Renfrewshire"
    RHONDDA_CYNON_TAF = "Rhondda Cynon Taf"
    RIBBLE_VALLEY = "Ribble Valley"
    RICHMOND_UPON_THAMES = "Richmond upon Thames"
    RICHMONDSHIRE = "Richmondshire"
    ROCHDALE = "Rochdale"
    ROCHFORD = "Rochford"
    ROSSENDALE = "Rossendale"
    ROTHER = "Rother"
    ROTHERHAM = "Rotherham"
    RUGBY = "Rugby"
    RUNNYMEDE = "Runnymede"
    RUSHCLIFFE = "Rushcliffe"
    RUSHMOOR = "Rushmoor"
    RUTLAND = "Rutland"
    RYEDALE = "Ryedale"
    SALFORD = "Salford"
    SANDWELL = "Sandwell"
    SCARBOROUGH = "Scarborough"
    SCOTTISH_BORDERS = "Scottish Borders"
    SEDGEMOOR = "Sedgemoor"
    SEFTON = "Sefton"
    SELBY = "Selby"
    SEVENOAKS = "Sevenoaks"
    SHEFFIELD = "Sheffield"
    SHETLAND_ISLANDS = "Shetland Islands"
    SHROPSHIRE = "Shropshire"
    SLOUGH = "Slough"
    SOLIHULL = "Solihull"
    SOMERSET = "Somerset"
    SOMERSET_WEST_AND_TAUNTON = "Somerset West and Taunton"
    SOUTH_AYRSHIRE = "South Ayrshire"
    SOUTH_CAMBRIDGESHIRE = "South Cambridgeshire"
    SOUTH_DERBYSHIRE = "South Derbyshire"
    SOUTH_GLOUCESTERSHIRE = "South Gloucestershire"
    SOUTH_HAMS = "South Hams"
    SOUTH_HOLLAND = "South Holland"
    SOUTH_KESTEVEN = "South Kesteven"
    SOUTH_LAKELAND = "South Lakeland"
    SOUTH_LANARKSHIRE = "South Lanarkshire"
    SOUTH_NORFOLK = "South Norfolk"
    SOUTH_NORTHAMPTONSHIRE = "South Northamptonshire"
    SOUTH_OXFORDSHIRE = "South Oxfordshire"
    SOUTH_RIBBLE = "South Ribble"
    SOUTH_SOMERSET = "South Somerset"
    SOUTH_STAFFORDSHIRE = "South Staffordshire"
    SOUTH_TYNESIDE = "South Tyneside"
    SOUTHAMPTON = "Southampton"
    SOUTHEND_ON_SEA = "Southend-on-Sea"
    SOUTHWARK = "Southwark"
    SPELTHORNE = "Spelthorne"
    ST_ALBANS = "St Albans"
    ST_HELENS = "St. Helens"
    STAFFORD = "Stafford"
    STAFFORDSHIRE_MOORLANDS = "Staffordshire Moorlands"
    STEVENAGE = "Stevenage"
    STIRLING = "Stirling"
    STOCKPORT = "Stockport"
    STOCKTON_ON_TEES = "Stockton-on-Tees"
    STOKE_ON_TRENT = "Stoke-on-Trent"
    STRATFORD_ON_AVON = "Stratford-on-Avon"
    STROUD = "Stroud"
    SUNDERLAND = "Sunderland"
    SURREY_HEATH = "Surrey Heath"
    SUTTON = "Sutton"
    SWALE = "Swale"
    SWANSEA = "Swansea"
    SWINDON = "Swindon"
    TAMESIDE = "Tameside"
    TAMWORTH = "Tamworth"
    TANDRIDGE = "Tandridge"
    TEIGNBRIDGE = "Teignbridge"
    TELFORD_AND_WREKIN = "Telford and Wrekin"
    TENDRING = "Tendring"
    TEST_VALLEY = "Test Valley"
    TEWKESBURY = "Tewkesbury"
    THANET = "Thanet"
    THREE_RIVERS = "Three Rivers"
    THURROCK = "Thurrock"
    TONBRIDGE_AND_MALLING = "Tonbridge and Malling"
    TORBAY = "Torbay"
    TORFAEN = "Torfaen"
    TORRIDGE = "Torridge"
    TOWER_HAMLETS = "Tower Hamlets"
    TRAFFORD = "Trafford"
    TUNBRIDGE_WELLS = "Tunbridge Wells"
    UTTLESFORD = "Uttlesford"
    VALE_OF_GLAMORGAN = "Vale of Glamorgan"
    VALE_OF_WHITE_HORSE = "Vale of White Horse"
    WAKEFIELD = "Wakefield"
    WALSALL = "Walsall"
    WALTHAM_FOREST = "Waltham Forest"
    WANDSWORTH = "Wandsworth"
    WARRINGTON = "Warrington"
    WARWICK = "Warwick"
    WATFORD = "Watford"
    WAVERLEY = "Waverley"
    WEALDEN = "Wealden"
    WELLINGBOROUGH = "Wellingborough"
    WELWYN_HATFIELD = "Welwyn Hatfield"
    WEST_BERKSHIRE = "West Berkshire"
    WEST_DEVON = "West Devon"
    WEST_DUNBARTONSHIRE = "West Dunbartonshire"
    WEST_LANCASHIRE = "West Lancashire"
    WEST_LINDSEY = "West Lindsey"
    WEST_LOTHIAN = "West Lothian"
    WEST_NORTHAMPTONSHIRE = "West Northamptonshire"
    WEST_OXFORDSHIRE = "West Oxfordshire"
    WEST_SUFFOLK = "West Suffolk"
    WESTMINSTER = "Westminster"
    WESTMORLAND_AND_FURNESS = "Westmorland and Furness"
    WIGAN = "Wigan"
    WILTSHIRE = "Wiltshire"
    WINCHESTER = "Winchester"
    WINDSOR_AND_MAIDENHEAD = "Windsor and Maidenhead"
    WIRRAL = "Wirral"
    WOKING = "Woking"
    WOKINGHAM = "Wokingham"
    WOLVERHAMPTON = "Wolverhampton"
    WORCESTER = "Worcester"
    WORTHING = "Worthing"
    WREXHAM = "Wrexham"
    WYCHAVON = "Wychavon"
    WYRE = "Wyre"
    WYRE_FOREST = "Wyre Forest"
    YORK = "York"


class local_authority(Variable):
    value_type = Enum
    possible_values = LocalAuthority
    default_value = LocalAuthority.MAIDSTONE
    entity = Household
    label = "Local Authority"
    documentation = "The local authority for this household (derived deterministically from oa_code when set)."
    definition_period = YEAR

    def formula(household, period, parameters):
        from policyengine_uk.utils.oa_resolver import (
            effective_oa_code,
            latest_stored_enum_names,
            lookup_oas,
        )

        oa = effective_oa_code(household, period)
        attrs = lookup_oas(oa)
        la_names = attrs.local_authority
        if attrs.legacy_local_authority is not None:
            from microcosm.geo.countries.uk import (
                UK_LEGACY_LOCAL_AUTHORITY_ABOLITION_YEAR,
            )

            year = period.start.year
            valid_members = LocalAuthority._member_map_
            la_names = np.array(
                [
                    leg
                    if (
                        leg
                        and year
                        < UK_LEGACY_LOCAL_AUTHORITY_ABOLITION_YEAR.get(leg, 2023)
                        and leg in valid_members
                    )
                    else cur
                    for cur, leg in zip(
                        attrs.local_authority.tolist(),
                        attrs.legacy_local_authority.tolist(),
                    )
                ],
                dtype=object,
            )
        if attrs.matched.all():
            return LocalAuthority.encode(la_names)
        from policyengine_uk.utils.oa_resolver import (
            _uk_enum_classes,
            enum_array_to_names,
            resolve_oa_code,
        )

        simulation = household.simulation
        branch_name = simulation.branch_name
        visible_branches = (
            simulation._get_visible_branch_names()
            if hasattr(simulation, "_get_visible_branch_names")
            else (branch_name,)
        )
        input_keys = getattr(simulation, "_user_input_keys", None)
        la_holder = simulation.get_holder("local_authority")
        la_is_inp = getattr(la_holder, "_is_input", None)
        n_hh = len(la_names)
        prior_la_vals: list[str] = [""] * n_hh
        prior_la_periods: list[object] = [None] * n_hh
        for kp in sorted(
            (p for p in la_holder.get_known_periods() if p.start < period.start),
            key=lambda p: p.start,
            reverse=True,
        ):
            if all(attrs.matched[i] or bool(prior_la_vals[i]) for i in range(n_hh)):
                break
            vals_arr = None
            for vb in visible_branches:
                arr = la_holder._get_array_from_storage(kp, vb)
                if arr is None:
                    continue
                if (
                    input_keys is None or ("local_authority", vb, kp) in input_keys
                ) and (la_is_inp is None or la_is_inp(kp, vb)):
                    vals_arr = arr
                break
            if vals_arr is None:
                continue
            names_kp = enum_array_to_names(vals_arr, LocalAuthority).tolist()
            for i in range(n_hh):
                if attrs.matched[i] or prior_la_vals[i] or i >= len(names_kp):
                    continue
                if names_kp[i] and names_kp[i] != "UNKNOWN":
                    prior_la_vals[i] = names_kp[i]
                    prior_la_periods[i] = kp

        if any(prior_la_vals):
            enum_map = _uk_enum_classes()
            cur_regions = household("region", period).decode_to_str().tolist()
            move_vars = [
                v
                for v in ("brma", "region", "country")
                if v in simulation.tax_benefit_system.variables
            ]
            move_holders = {v: simulation.get_holder(v) for v in move_vars}
            filtered_prior = []
            for i, (la_v, kp_la, cur_reg) in enumerate(
                zip(prior_la_vals, prior_la_periods, cur_regions)
            ):
                if attrs.matched[i] or not la_v or la_v == "UNKNOWN":
                    filtered_prior.append(LocalAuthority.MAIDSTONE.name)
                    continue
                # Collect any explicit BRMA/region/country inputs strictly AFTER
                # the period that set local_authority (up to current period).
                newer_constraints: dict[str, str] = {}
                for mv, mh in move_holders.items():
                    mv_is_inp = getattr(mh, "_is_input", None)
                    for mkp in sorted(
                        (
                            p
                            for p in mh.get_known_periods()
                            if kp_la.start < p.start <= period.start
                        ),
                        key=lambda p: p.start,
                        reverse=True,
                    ):
                        m_arr = None
                        for vb in visible_branches:
                            arr = mh._get_array_from_storage(mkp, vb)
                            if arr is None:
                                continue
                            if (input_keys is None or (mv, vb, mkp) in input_keys) and (
                                mv_is_inp is None or mv_is_inp(mkp, vb)
                            ):
                                m_arr = arr
                            break
                        if m_arr is None:
                            continue
                        m_names = enum_array_to_names(m_arr, enum_map[mv]).tolist()
                        if i < len(m_names) and m_names[i] and m_names[i] != "UNKNOWN":
                            newer_constraints[mv] = m_names[i]
                            break
                if newer_constraints:
                    try:
                        resolve_oa_code({"local_authority": la_v, **newer_constraints})
                        filtered_prior.append(la_v)
                    except ValueError:
                        # Newer move (e.g. brma='LOTHIAN' after GLASGOW_CITY) conflicts
                        # with stale LA; resolve deterministic LA from newer constraint.
                        try:
                            derived_la = str(
                                resolve_oa_code(newer_constraints).attributes.get(
                                    "local_authority", ""
                                )
                                or ""
                            )
                            filtered_prior.append(
                                derived_la
                                if derived_la in LocalAuthority._member_map_
                                else LocalAuthority.MAIDSTONE.name
                            )
                        except ValueError:
                            filtered_prior.append(LocalAuthority.MAIDSTONE.name)
                    continue
                if cur_reg and cur_reg != "UNKNOWN":
                    try:
                        la_reg = str(
                            resolve_oa_code({"local_authority": la_v}).attributes.get(
                                "region", ""
                            )
                            or ""
                        )
                    except ValueError:
                        la_reg = ""
                    if la_reg and la_reg != cur_reg:
                        filtered_prior.append(LocalAuthority.MAIDSTONE.name)
                        continue
                filtered_prior.append(la_v)
            fallback = np.asarray(filtered_prior, dtype=object)
        else:
            fallback = LocalAuthority.MAIDSTONE.name
        resolved = np.where(attrs.matched, la_names, fallback)
        return LocalAuthority.encode(resolved)
