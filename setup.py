from setuptools import setup

setup(
    name='proxyz',
    version='1.0.0',
    py_modules=['proxyScraper', 'proxyChecker'],
    install_requires=[
        'httpx',
        'beautifulsoup4',
        'pysocks',
    ],
    entry_points={
        'console_scripts': [
            'proxy_scraper=proxyScraper:main',
            'proxy_checker=proxyChecker:main',
        ],
    },
    include_package_data=True,
    package_data={
        '': ['user_agents.txt'],
    },
    description='scrape proxies from more than 5 different sources and check which ones are still alive',
    long_description=open('README.md').read(),
    long_description_content_type='text/markdown',
    url='https://github.com/aKamrani/proxy-scraper',
    classifiers=[
        'Programming Language :: Python :: 3',
        'License :: OSI Approved :: MIT License',
        'Operating System :: OS Independent',
    ],
    python_requires='>=3.7',
)
