from datetime import date

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction

from civic.models import PoliticianSource, Source
from politicians.models import Party, Politician, Position, TermOfOffice

PARTIES = [
    ('Partido Federal ng Pilipinas', 'PFP'),
    ('Hugpong ng Pagbabago', 'HNP'),
    ('Nacionalista Party', 'NP'),
    ("Nationalist People's Coalition", 'NPC'),
    ('Partido Demokratiko Pilipino', 'PDP'),
    ('Lakas–CMD', 'Lakas-CMD'),
    ('Liberal Party', 'LP'),
    ('Katipunan ng Nagkakaisang Pilipino', 'KANP'),
    ("Akbayan Citizens' Action Party", 'Akbayan'),
    ('Pwersa ng Masang Pilipino', 'PMP'),
]

OFFICIALS = [
    {
        'first_name': 'Ferdinand',
        'last_name': 'Marcos Jr.',
        'birth_date': date(1957, 9, 13),
        'party': 'Partido Federal ng Pilipinas',
        'terms': [
            ('President', 2022, 2028),
            ('Senator', 2010, 2016),
        ],
        'biography': (
            'Ferdinand Romualdez Marcos Jr. serves as the 17th President of the Philippines, '
            'assuming office on June 30, 2022. Before the presidency, he served in the Senate '
            'from 2010 to 2016, where he chaired the Committees on Local Government and Public '
            'Works, and previously represented the 2nd District of Ilocos Norte and served as '
            'Governor of Ilocos Norte.'
        ),
    },
    {
        'first_name': 'Sara',
        'last_name': 'Duterte',
        'birth_date': date(1978, 5, 31),
        'party': 'Hugpong ng Pagbabago',
        'terms': [
            ('Vice President', 2022, 2028),
        ],
        'biography': (
            'Sara Zimmerman Duterte serves as the 15th Vice President of the Philippines, '
            'elected in May 2022. A lawyer by training, she previously served multiple terms '
            'as Mayor and Vice Mayor of Davao City and concurrently headed the Department of '
            'Education from June 2022 to July 2024.'
        ),
    },
    {
        'first_name': 'Bam',
        'last_name': 'Aquino',
        'birth_date': date(1977, 5, 7),
        'party': 'Katipunan ng Nagkakaisang Pilipino',
        'terms': [
            ('Senator', 2025, 2031),
            ('Senator', 2013, 2019),
        ],
        'biography': (
            'Paolo Benigno "Bam" Aguirre Aquino IV returned to the Philippine Senate in 2025 '
            'after previously serving as Senator from 2013 to 2019. Known for authoring the '
            'Universal Access to Quality Tertiary Education Act (free college tuition law) and '
            'the Go Negosyo Act, he earlier chaired the National Youth Commission.'
        ),
    },
    {
        'first_name': 'Alan Peter',
        'last_name': 'Cayetano',
        'birth_date': date(1970, 10, 28),
        'party': 'Nacionalista Party',
        'terms': [
            ('Senator', 2022, 2028),
            ('Senator', 2013, 2017),
        ],
        'biography': (
            'Alan Peter Schramm Cayetano is a lawyer and legislator serving in the Senate for '
            'the 2022–2028 term, where he serves as Senate Minority Leader in the 20th Congress. '
            'He previously served as Speaker of the House of Representatives (2019–2020), '
            'Secretary of Foreign Affairs (2017–2018), and multi-term Senator starting in 2007.'
        ),
    },
    {
        'first_name': 'Pia',
        'last_name': 'Cayetano',
        'birth_date': date(1966, 3, 22),
        'party': 'Nacionalista Party',
        'terms': [
            ('Senator', 2025, 2031),
            ('Senator', 2019, 2025),
        ],
        'biography': (
            'Pilar Juliana "Pia" Schramm Cayetano is a lawyer, economist, and senior legislator '
            're-elected to the Senate in 2025. Across multiple Senate terms, she has sponsored '
            'landmark health, education, and women\'s rights laws including the Sin Tax Reform, '
            'Expanded Maternity Leave, and Corporate Recovery and Tax Incentives legislation.'
        ),
    },
    {
        'first_name': 'Ronald',
        'last_name': 'dela Rosa',
        'birth_date': date(1962, 1, 21),
        'party': 'Partido Demokratiko Pilipino',
        'terms': [
            ('Senator', 2025, 2031),
            ('Senator', 2019, 2025),
        ],
        'biography': (
            'Ronald Marapon dela Rosa was first elected to the Senate in 2019 and re-elected in '
            '2025, chairing the Committee on Public Order and Dangerous Drugs. A graduate of the '
            'Philippine Military Academy Class of 1986, he previously served as Chief of the '
            'Philippine National Police and Director General of the Bureau of Corrections.'
        ),
    },
    {
        'first_name': 'JV',
        'last_name': 'Ejercito',
        'birth_date': date(1969, 12, 26),
        'party': "Nationalist People's Coalition",
        'terms': [
            ('Senator', 2022, 2028),
            ('Senator', 2013, 2019),
        ],
        'biography': (
            'Joseph Victor Gomez Ejercito returned to the Senate in 2022 after an earlier term '
            'from 2013 to 2019. He was the principal sponsor of the Universal Health Care Act '
            'and the creation of the Department of Human Settlements and Urban Development, '
            'after previously serving three terms as Mayor and one term as Representative of San Juan.'
        ),
    },
    {
        'first_name': 'Francis',
        'last_name': 'Escudero',
        'birth_date': date(1969, 10, 10),
        'party': "Nationalist People's Coalition",
        'terms': [
            ('Senator', 2022, 2028),
            ('Senator', 2013, 2019),
        ],
        'biography': (
            'Francis Joseph "Chiz" Guevara Escudero is a lawyer and veteran lawmaker serving '
            'the 2022–2028 Senate term, including service as Senate President during the 19th '
            'Congress. Before returning to the Senate, he served as Governor of Sorsogon '
            '(2019–2022), two prior Senate terms (2007–2019), and three terms in the House.'
        ),
    },
    {
        'first_name': 'Jinggoy',
        'last_name': 'Estrada',
        'birth_date': date(1963, 2, 17),
        'party': 'Pwersa ng Masang Pilipino',
        'terms': [
            ('Senator', 2022, 2028),
            ('Senator', 2010, 2016),
        ],
        'biography': (
            'Jose Pimentel "Jinggoy" Ejercito Jr. was elected to the Senate in 2022 after two '
            'earlier terms from 2004 to 2016, during which he served as Senate President Pro '
            'Tempore and chaired the Committee on Labor, Employment and Human Resources '
            'Development. He began his public career as Vice Mayor and three-term Mayor of San Juan.'
        ),
    },
    {
        'first_name': 'Win',
        'last_name': 'Gatchalian',
        'birth_date': date(1974, 4, 6),
        'party': "Nationalist People's Coalition",
        'terms': [
            ('Senator', 2022, 2028),
            ('Senator', 2016, 2022),
        ],
        'biography': (
            'Sherwin Ting Gatchalian is a two-term Senator (first elected in 2016 and re-elected '
            'in 2022) serving in Senate leadership during the 20th Congress. He has focused on '
            'basic and higher education reform, energy policy, and fiscal legislation following '
            'three terms as Mayor and two terms as Representative of Valenzuela City.'
        ),
    },
    {
        'first_name': 'Bong',
        'last_name': 'Go',
        'birth_date': date(1974, 6, 14),
        'party': 'Partido Demokratiko Pilipino',
        'terms': [
            ('Senator', 2025, 2031),
            ('Senator', 2019, 2025),
        ],
        'biography': (
            'Christopher Lawrence "Bong" Tesoro Go was first elected to the Senate in 2019 and '
            're-elected in 2025. Chairing the Committee on Health and Demography, he authored '
            'the Malasakit Centers Act to streamline medical assistance in government hospitals '
            'after previously serving as Special Assistant to the President from 2016 to 2018.'
        ),
    },
    {
        'first_name': 'Risa',
        'last_name': 'Hontiveros',
        'birth_date': date(1966, 2, 24),
        'party': "Akbayan Citizens' Action Party",
        'terms': [
            ('Senator', 2022, 2028),
            ('Senator', 2016, 2022),
        ],
        'biography': (
            'Ana Theresia "Risa" Navarro Hontiveros-Baraquel is serving her second consecutive '
            'Senate term (2022–2028) after earlier representing Akbayan in the House of '
            'Representatives. She authored the Philippine Mental Health Law, the Safe Spaces '
            'Act, and the Expanded Solo Parents Welfare Act, and leads Senate oversight inquiries.'
        ),
    },
    {
        'first_name': 'Panfilo',
        'last_name': 'Lacson',
        'birth_date': date(1948, 6, 1),
        'party': None,
        'terms': [
            ('Senator', 2025, 2031),
            ('Senator', 2016, 2022),
        ],
        'biography': (
            'Panfilo "Ping" Morena Lacson returned to the Senate in 2025 after three prior '
            'terms (2001–2013 and 2016–2022). Known for budget scrutiny and anti-graft '
            'advocacy, the Philippine Military Academy Class of 1971 graduate previously served '
            'as Chief of the Philippine National Police from 1999 to 2001.'
        ),
    },
    {
        'first_name': 'Lito',
        'last_name': 'Lapid',
        'birth_date': date(1955, 10, 25),
        'party': "Nationalist People's Coalition",
        'terms': [
            ('Senator', 2025, 2031),
            ('Senator', 2019, 2025),
        ],
        'biography': (
            'Manuel "Lito" Mercado Lapid was re-elected to the Senate in 2025 after serving '
            'from 2004 to 2016 and 2019 to 2025. He authored the Free Legal Assistance Act '
            'of 2010 and earlier served as Vice Governor and three-term Governor of Pampanga '
            'from 1995 to 2004.'
        ),
    },
    {
        'first_name': 'Loren',
        'last_name': 'Legarda',
        'birth_date': date(1960, 1, 28),
        'party': "Nationalist People's Coalition",
        'terms': [
            ('Senator', 2022, 2028),
            ('Senator', 2013, 2019),
        ],
        'biography': (
            'Lorna Regina "Loren" Bautista Legarda is a four-term Senator serving the 2022–2028 '
            'term and former Senate President Pro Tempore. A broadcast journalist before '
            'entering public service, she has authored major environmental, climate-adaptation, '
            'and cultural heritage statutes and represented Antique in the House (2019–2022).'
        ),
    },
    {
        'first_name': 'Rodante',
        'last_name': 'Marcoleta',
        'birth_date': date(1953, 7, 29),
        'party': 'Partido Demokratiko Pilipino',
        'terms': [
            ('Senator', 2025, 2031),
        ],
        'biography': (
            'Rodante Dizon Marcoleta was elected to the Senate in May 2025 for the 2025–2031 '
            'term. A lawyer and veteran parliamentarian, he previously served multiple terms in '
            'the House of Representatives as partylist representative for Alagad and SAGIP, '
            'including service as Deputy Speaker.'
        ),
    },
    {
        'first_name': 'Imee',
        'last_name': 'Marcos',
        'birth_date': date(1955, 11, 12),
        'party': 'Nacionalista Party',
        'terms': [
            ('Senator', 2025, 2031),
            ('Senator', 2019, 2025),
        ],
        'biography': (
            'Maria Imelda Josefa Remedios "Imee" Romualdez Marcos was first elected to the '
            'Senate in 2019 and re-elected in 2025, chairing the Committee on Foreign Relations '
            'and Electoral Reforms. She previously served three terms as Governor of Ilocos '
            'Norte (2010–2019) and three terms in the House of Representatives.'
        ),
    },
    {
        'first_name': 'Robin',
        'last_name': 'Padilla',
        'birth_date': date(1969, 11, 23),
        'party': 'Partido Demokratiko Pilipino',
        'terms': [
            ('Senator', 2022, 2028),
        ],
        'biography': (
            'Robinhood Ferdinand Cariño Padilla entered the Senate in 2022 after topping the '
            'national senatorial race. In the Senate, he has chaired the Committees on '
            'Constitutional Amendments and Revision of Codes, Public Information and Mass Media, '
            'and Cultural Communities and Muslim Affairs.'
        ),
    },
    {
        'first_name': 'Kiko',
        'last_name': 'Pangilinan',
        'birth_date': date(1963, 8, 24),
        'party': 'Liberal Party',
        'terms': [
            ('Senator', 2025, 2031),
            ('Senator', 2016, 2022),
        ],
        'biography': (
            'Francis Pancratius "Kiko" Nepomuceno Pangilinan returned to the Senate in 2025 '
            'after three prior terms (2001–2013 and 2016–2022). A lawyer and former student '
            'leader, he authored the Sagip Saka Act favoring smallholder farmers and fisherfolk '
            'and served as Presidential Assistant for Food Security and Agricultural Modernization.'
        ),
    },
    {
        'first_name': 'Tito',
        'last_name': 'Sotto',
        'birth_date': date(1948, 8, 24),
        'party': "Nationalist People's Coalition",
        'terms': [
            ('Senator', 2025, 2031),
            ('Senator', 2016, 2022),
        ],
        'biography': (
            'Vicente "Tito" Castelo Sotto III returned to the Senate in 2025, serving as Senate '
            'President Pro Tempore in the 20th Congress after four previous terms between 1992 '
            'and 2022, including four years as Senate President (2018–2022). He began his '
            'elected career as Vice Mayor of Quezon City.'
        ),
    },
    {
        'first_name': 'Erwin',
        'last_name': 'Tulfo',
        'birth_date': date(1964, 8, 10),
        'party': 'Lakas–CMD',
        'terms': [
            ('Senator', 2025, 2031),
        ],
        'biography': (
            'Erwin Teshiba Tulfo was elected to the Senate in May 2025 for the 2025–2031 term. '
            'A longtime broadcast journalist and public affairs anchor, he previously served as '
            'Secretary of Social Welfare and Development in 2022 and as House representative '
            'for the ACT-CIS Partylist during the 19th Congress.'
        ),
    },
    {
        'first_name': 'Raffy',
        'last_name': 'Tulfo',
        'birth_date': date(1960, 3, 12),
        'party': None,
        'terms': [
            ('Senator', 2022, 2028),
        ],
        'biography': (
            'Rafael "Raffy" Teshiba Tulfo was elected to the Senate in 2022 as an independent '
            'after decades in broadcast journalism and public service radio. In the Senate, he '
            'has chaired the Committees on Migrant Workers, Energy, and Public Services, '
            'focusing on overseas Filipino worker welfare and labor protection.'
        ),
    },
    {
        'first_name': 'Camille',
        'last_name': 'Villar',
        'birth_date': date(1985, 1, 25),
        'party': 'Nacionalista Party',
        'terms': [
            ('Senator', 2025, 2031),
        ],
        'biography': (
            'Camille Lydia Aguilar Villar was elected to the Senate in May 2025 for the '
            '2025–2031 term. Before joining the upper chamber, she represented the Lone '
            'District of Las Piñas in the House of Representatives from 2019 to 2025, where '
            'she also served as a House Deputy Speaker.'
        ),
    },
    {
        'first_name': 'Mark',
        'last_name': 'Villar',
        'birth_date': date(1978, 8, 14),
        'party': 'Nacionalista Party',
        'terms': [
            ('Senator', 2022, 2028),
        ],
        'biography': (
            'Mark Aguilar Villar was elected to the Senate in 2022 for the 2022–2028 term, '
            'focusing on trade, commerce, entrepreneurship, and infrastructure policy. He '
            'previously served as Secretary of Public Works and Highways (2016–2021) and two '
            'terms as Representative of Las Piñas (2010–2016).'
        ),
    },
    {
        'first_name': 'Joel',
        'last_name': 'Villanueva',
        'birth_date': date(1975, 8, 2),
        'party': None,
        'terms': [
            ('Senator', 2022, 2028),
            ('Senator', 2016, 2022),
        ],
        'biography': (
            'Emmanuel Joel Jose Villanueva is serving his second Senate term (2022–2028), having '
            'previously served as Senate Majority Leader. Before entering the Senate in 2016, he '
            'directed the Technical Education and Skills Development Authority (TESDA, 2010–2015) '
            'and served three terms in the House for CIBAC Partylist, authoring the Doktor Para sa Bayan Act.'
        ),
    },
    {
        'first_name': 'Juan Miguel',
        'last_name': 'Zubiri',
        'birth_date': date(1969, 4, 13),
        'party': None,
        'terms': [
            ('Senator', 2022, 2028),
            ('Senator', 2016, 2022),
        ],
        'biography': (
            'Juan Miguel "Migz" Fernandez Zubiri is a multi-term Senator serving the 2022–2028 '
            'term, including service as Senate President (2022–2024) and Majority Leader. After '
            'three terms representing Bukidnon in the House of Representatives, he authored key '
            'measures including the Renewable Energy Act, Biofuels Act, and Bangsamoro Organic Law.'
        ),
    },
]


class Command(BaseCommand):
    help = 'Seed or update verified 20th Congress national officials and full biographies.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--username',
            default='',
            help='Optional username to assign as created_by when creating new profiles.',
        )

    @transaction.atomic
    def handle(self, *args, **options):
        User = get_user_model()
        creator = None
        username = options['username'].strip()
        if username:
            creator = User.objects.filter(username=username).first()
        if creator is None:
            creator = User.objects.filter(role__in=['editor', 'admin']).order_by('pk').first()

        positions = {}
        for name, rank in [('President', 1), ('Vice President', 2), ('Senator', 3)]:
            pos, _ = Position.objects.get_or_create(name=name, defaults={'rank': rank})
            positions[name] = pos

        parties = {}
        for name, abbr in PARTIES:
            party, _ = Party.objects.update_or_create(
                name=name,
                defaults={'abbreviation': abbr},
            )
            parties[name] = party

        created_count = 0
        updated_count = 0

        official_gazette, _ = Source.objects.get_or_create(
            url='https://www.officialgazette.gov.ph/',
            defaults={
                'title': 'Official Gazette of the Republic of the Philippines',
                'created_by': creator,
            },
        )
        senate_source, _ = Source.objects.get_or_create(
            url='https://web.senate.gov.ph/senators/sen20th.asp',
            defaults={
                'title': 'Senate of the Philippines — 20th Congress Roster',
                'created_by': creator,
            },
        )

        for entry in OFFICIALS:
            party_obj = parties.get(entry['party']) if entry['party'] else None
            politician = Politician.objects.filter(
                first_name__iexact=entry['first_name'],
                last_name__iexact=entry['last_name'],
            ).first()

            if politician is None:
                politician = Politician.objects.create(
                    first_name=entry['first_name'],
                    last_name=entry['last_name'],
                    birth_date=entry['birth_date'],
                    party=party_obj,
                    biography=entry['biography'],
                    status=Politician.Status.PUBLISHED,
                    created_by=creator,
                )
                created_count += 1
            else:
                politician.first_name = entry['first_name']
                politician.last_name = entry['last_name']
                politician.birth_date = entry['birth_date']
                politician.party = party_obj
                politician.biography = entry['biography']
                politician.status = Politician.Status.PUBLISHED
                if politician.created_by_id is None and creator is not None:
                    politician.created_by = creator
                politician.save()
                updated_count += 1

            primary_pos = entry['terms'][0][0] if entry['terms'] else 'Senator'
            default_source = (
                official_gazette if primary_pos in ('President', 'Vice President') else senate_source
            )
            PoliticianSource.objects.get_or_create(
                politician=politician,
                source=default_source,
            )

            desired_keys = set()
            for pos_name, start_year, end_year in entry['terms']:
                pos = positions[pos_name]
                desired_keys.add((pos.pk, start_year))
                TermOfOffice.objects.update_or_create(
                    politician=politician,
                    position=pos,
                    start_year=start_year,
                    defaults={'end_year': end_year},
                )

            for existing_term in politician.terms.all():
                if (existing_term.position_id, existing_term.start_year) not in desired_keys:
                    existing_term.delete()

        self.stdout.write(
            self.style.SUCCESS(
                f'Loaded {len(OFFICIALS)} verified profiles ({created_count} created, {updated_count} updated).'
            )
        )
