from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction

from civic.models import (
    Article,
    ArticleSource,
    Claim,
    ClaimSource,
    ContentStatus,
    DictionaryTerm,
    Source,
)
from politicians.models import Politician

# 50 verified Philippine civic and legislative terms (SDD Section 1.6 & 1.7)
DICTIONARY_TERMS = [
    (
        'Act (Republic Act)',
        'A law passed by both houses of the Congress of the Philippines and signed by the President, or enacted after a congressional override of a presidential veto.',
    ),
    (
        'Appropriations Bill',
        'A proposed law authorizing the national government to spend public funds for specific agencies, programs, and projects during a fiscal year.',
    ),
    (
        'Bicameral Conference Committee',
        'A joint panel of Senators and Representatives convened to reconcile differing versions of a bill passed separately by the Senate and the House of Representatives.',
    ),
    (
        'Bill',
        'A draft legislative proposal filed in either the Senate or the House of Representatives that must pass three readings in both chambers before becoming law.',
    ),
    (
        'Bill of Rights',
        'Article III of the 1987 Philippine Constitution enumerating fundamental civil and political freedoms protected against government abuse.',
    ),
    (
        'Budget Call',
        'The official directive issued by the Department of Budget and Management instructing government agencies to prepare their annual budget proposals.',
    ),
    (
        'Cabinet',
        'The body of executive department secretaries appointed by the President to lead national agencies and advise on public policy.',
    ),
    (
        'Caucus',
        'An informal meeting of lawmakers belonging to a political party, bloc, or chamber to discuss strategy, leadership, or pending legislation.',
    ),
    (
        'Checks and Balances',
        'The constitutional principle allowing the Executive, Legislative, and Judicial branches to limit and review each other’s powers.',
    ),
    (
        'Civic Literacy',
        'The knowledge and skills citizens need to understand government institutions, verify public information, and participate meaningfully in democracy.',
    ),
    (
        'Commission on Appointments',
        'A constitutional body composed of the Senate President, twelve Senators, and twelve Representatives that confirms key presidential appointments.',
    ),
    (
        'Commission on Audit (COA)',
        'An independent constitutional commission mandated to examine, audit, and settle all accounts pertaining to government revenues and expenditures.',
    ),
    (
        'Commission on Elections (COMELEC)',
        'An independent constitutional body tasked with enforcing and administering all laws relative to the conduct of elections, plebiscites, initiatives, and referenda.',
    ),
    (
        'Committee Hearing',
        'A formal legislative meeting where a congressional committee examines proposed bills, hears resource persons, and gathers public testimony.',
    ),
    (
        'Concurrent Resolution',
        'A formal expression of sentiment or administrative decision adopted by both chambers of Congress that does not carry the force of law.',
    ),
    (
        'Constituency',
        'The body of citizens and voters represented by an elected official or served by a legislative district or national office.',
    ),
    (
        'Constitution',
        'The supreme law of the Republic of the Philippines (1987 Constitution) establishing the framework of government and the rights of citizens.',
    ),
    (
        'Due Process',
        'The constitutional guarantee that no person shall be deprived of life, liberty, or property without fair legal procedures and notice.',
    ),
    (
        'Electoral Tribunal',
        'A specialized constitutional body (SET, HRET, or PET) serving as the sole judge of all contests relating to the election, returns, and qualifications of officials.',
    ),
    (
        'Enrolled Bill',
        'The final, certified copy of a bill passed identically by both chambers of Congress and transmitted to the President for signature or veto.',
    ),
    (
        'Executive Order',
        'An official directive issued by the President providing rules of a general or permanent character to implement constitutional or statutory powers.',
    ),
    (
        'Executive Privilege',
        'The limited legal authority of the President to withhold certain sensitive diplomatic, military, or internal executive communications from disclosure.',
    ),
    (
        'Filibuster',
        'A parliamentary tactic in which a legislator prolongs debate to delay or prevent a vote on a pending measure.',
    ),
    (
        'General Appropriations Act (GAA)',
        'The annual national budget law enacted by Congress authorizing government spending for a calendar fiscal year.',
    ),
    (
        'Graft and Corruption',
        'The dishonest or unlawful use of public office, authority, or funds for private gain, penalized under Republic Act No. 3019 and related laws.',
    ),
    (
        'House of Representatives',
        'The lower chamber of the Philippine Congress composed of district representatives and party-list representatives elected for three-year terms.',
    ),
    (
        'Impeachment',
        'The constitutional process by which the House initiates charges and the Senate tries high officials such as the President, Vice President, or Supreme Court Justices for removal.',
    ),
    (
        'Implementing Rules and Regulations (IRR)',
        'Detailed administrative guidelines issued by an executive agency to carry out the provisions of a newly enacted law.',
    ),
    (
        'Interpellation',
        'The formal questioning of a bill’s sponsor by fellow lawmakers on the chamber floor during second reading debates.',
    ),
    (
        'Joint Resolution',
        'A legislative measure passed by both houses and approved by the President, typically used for limited, temporary, or administrative matters.',
    ),
    (
        'Judicial Review',
        'The constitutional power of the courts, led by the Supreme Court, to declare executive acts or laws unconstitutional.',
    ),
    (
        'Lapse Into Law',
        'The automatic enactment of an enrolled bill into law when the President neither signs nor vetoes it within 30 days of receipt.',
    ),
    (
        'Legislative Inquiry in Aid of Legislation',
        'An official investigation conducted by Congress or its committees to gather facts needed to craft or amend laws.',
    ),
    (
        'Line-Item Veto',
        'The President’s constitutional power to disapprove specific items in an appropriations, revenue, or tariff bill without rejecting the entire measure.',
    ),
    (
        'Local Government Unit (LGU)',
        'A political subdivision of the Philippines—province, city, municipality, or barangay—exercising local autonomy under the Local Government Code.',
    ),
    (
        'Majority Bloc',
        'The coalition of lawmakers in a legislative chamber who voted for the presiding officer and generally set the legislative agenda.',
    ),
    (
        'Minority Bloc',
        'Lawmakers who did not vote for the winning Senate President or House Speaker and serve as the formal legislative opposition and fiscalizer.',
    ),
    (
        'Ombudsman (Tanodbayan)',
        'An independent constitutional office empowered to investigate and prosecute acts or omissions of public officials that appear illegal, unjust, or improper.',
    ),
    (
        'Oversight Committee',
        'A congressional panel assigned to monitor how executive agencies implement specific laws and spend appropriated public funds.',
    ),
    (
        'Party-List System',
        'The constitutional mechanism allocating 20% of House seats to registered national, regional, and sectoral parties representing marginalized and underrepresented groups.',
    ),
    (
        'Plebiscite',
        'A direct vote by the electorate to approve or reject a constitutional amendment or the creation, merger, or division of a local government unit.',
    ),
    (
        'Plenary Session',
        'A formal sitting of the entire membership of the Senate or House of Representatives to debate and vote on legislative business.',
    ),
    (
        'Privilege Speech',
        'An address delivered on the floor by a legislator on a matter of public interest, protected by parliamentary immunity.',
    ),
    (
        'Quorum',
        'The minimum number of members—usually a majority of a chamber or committee—required to be present to validly conduct official business.',
    ),
    (
        'Referendum',
        'The power of the electorate to approve or reject legislation enacted by Congress or a local legislative body through a direct vote.',
    ),
    (
        'SALN (Statement of Assets, Liabilities, and Net Worth)',
        'An annual sworn financial disclosure required of public officials and employees under the Constitution and RA 6713 to promote transparency.',
    ),
    (
        'Senate of the Philippines',
        'The upper chamber of Congress composed of 24 Senators elected at large nationwide for six-year terms, with half elected every three years.',
    ),
    (
        'Separation of Powers',
        'The division of governmental authority into three co-equal branches—Executive, Legislative, and Judicial—to prevent concentration of power.',
    ),
    (
        'Subpoena',
        'A formal order issued by a court or legislative committee compelling a witness to appear and testify or to produce specific documents.',
    ),
    (
        'Veto Override',
        'The constitutional procedure by which a two-thirds vote of all members of both the Senate and House enacts a bill despite a presidential veto.',
    ),
]

SEED_SOURCES = [
    (
        'Official Gazette of the Republic of the Philippines',
        'https://www.officialgazette.gov.ph/',
    ),
    (
        'Senate of the Philippines — 20th Congress Roster',
        'https://web.senate.gov.ph/senators/sen20th.asp',
    ),
    (
        'Department of Budget and Management — National Expenditure Program',
        'https://www.dbm.gov.ph/index.php/budget-documents',
    ),
    (
        'Philippine Statistics Authority — Official Economic Indicators',
        'https://psa.gov.ph/',
    ),
    (
        'Commission on Audit — Annual Financial Reports',
        'https://www.coa.gov.ph/reports/annual-financial-reports/',
    ),
    (
        'COMELEC — 2025 National and Local Elections Official Results',
        'https://comelec.gov.ph/',
    ),
]

SEED_ARTICLES = [
    (
        '20th Congress Convenes With Focus on Budget Oversight and Social Legislation',
        (
            'Members of the 20th Congress opened regular sessions with committee reorganizations '
            'and priority hearings on the annual national budget, healthcare access, and education '
            'funding. Citizens can review the roster of serving Senators alongside official legislative '
            'records published by the Senate and the Official Gazette.'
        ),
        [
            'https://web.senate.gov.ph/senators/sen20th.asp',
            'https://www.officialgazette.gov.ph/',
        ],
    ),
    (
        'DBM Publishes National Budget Documents for Public Review',
        (
            'The Department of Budget and Management released the National Expenditure Program and '
            'People’s Budget materials outlining proposed allocations across education, infrastructure, '
            'health, and social protection so citizens and civil society groups can inspect agency budgets '
            'prior to congressional deliberations.'
        ),
        [
            'https://www.dbm.gov.ph/index.php/budget-documents',
            'https://www.coa.gov.ph/reports/annual-financial-reports/',
        ],
    ),
    (
        'COMELEC Certifies Newly Elected Senators for the 2025–2031 Term',
        (
            'Following the 2025 midterm elections, the Commission on Elections proclaimed the twelve '
            'winning senatorial candidates joining the 20th Congress for six-year terms running through '
            '2031, updating the composition of the upper chamber.'
        ),
        [
            'https://comelec.gov.ph/',
            'https://web.senate.gov.ph/senators/sen20th.asp',
        ],
    ),
]


class Command(BaseCommand):
    help = 'Load 50 civic dictionary terms, verified sources, sample news entries, and sample claim comparisons.'

    @transaction.atomic
    def handle(self, *args, **options):
        User = get_user_model()
        creator = User.objects.filter(role__in=['editor', 'admin']).order_by('pk').first()

        # 1. Seed sources
        sources_by_url = {}
        for title, url in SEED_SOURCES:
            src, _ = Source.objects.update_or_create(
                url=url,
                defaults={'title': title, 'created_by': creator},
            )
            sources_by_url[url] = src

        # 2. Seed 50 dictionary terms
        terms_created = 0
        for term_name, definition in DICTIONARY_TERMS:
            _, created = DictionaryTerm.objects.update_or_create(
                term=term_name,
                defaults={
                    'definition': definition,
                    'status': ContentStatus.PUBLISHED,
                    'created_by': creator,
                },
            )
            if created:
                terms_created += 1

        # 3. Seed sample news articles
        articles_created = 0
        for title, summary, urls in SEED_ARTICLES:
            article, created = Article.objects.update_or_create(
                title=title,
                defaults={
                    'summary': summary,
                    'status': ContentStatus.PUBLISHED,
                    'created_by': creator,
                },
            )
            if created:
                articles_created += 1
            for url in urls:
                ArticleSource.objects.get_or_create(article=article, source=sources_by_url[url])

        # 4. Seed sample claim comparisons (attached to existing seeded politicians when present)
        claims_created = 0
        sample_claims = [
            (
                'Marcos Jr.',
                'National infrastructure and social protection budgets were prioritized in the annual expenditure program to sustain economic growth.',
                [
                    ('https://www.dbm.gov.ph/index.php/budget-documents', ClaimSource.Relationship.SUPPORTS),
                    ('https://www.coa.gov.ph/reports/annual-financial-reports/', ClaimSource.Relationship.CONFLICTS),
                ],
            ),
            (
                'Hontiveros',
                'Public audit transparency and legislative oversight hearings are essential to ensure appropriated health and welfare funds reach intended beneficiaries.',
                [
                    ('https://www.coa.gov.ph/reports/annual-financial-reports/', ClaimSource.Relationship.SUPPORTS),
                    ('https://www.officialgazette.gov.ph/', ClaimSource.Relationship.SUPPORTS),
                ],
            ),
            (
                'Aquino',
                'Sustained public investment in tertiary education and economic indicators directly strengthens workforce participation among young Filipinos.',
                [
                    ('https://psa.gov.ph/', ClaimSource.Relationship.SUPPORTS),
                    ('https://www.dbm.gov.ph/index.php/budget-documents', ClaimSource.Relationship.CONFLICTS),
                ],
            ),
        ]

        for last_name, text, links in sample_claims:
            pol = Politician.objects.filter(last_name__iexact=last_name).first()
            if not pol:
                continue
            claim, created = Claim.objects.get_or_create(
                politician=pol,
                claim_text=text,
                defaults={'status': ContentStatus.PUBLISHED, 'created_by': creator},
            )
            if created:
                claims_created += 1
            for url, rel in links:
                ClaimSource.objects.update_or_create(
                    claim=claim,
                    source=sources_by_url[url],
                    defaults={'relationship': rel},
                )

        self.stdout.write(
            self.style.SUCCESS(
                f'Loaded civic seed data: {len(DICTIONARY_TERMS)} dictionary terms ({terms_created} new), '
                f'{len(SEED_SOURCES)} sources, {len(SEED_ARTICLES)} news entries ({articles_created} new), '
                f'and {claims_created} new sample claims.'
            )
        )
