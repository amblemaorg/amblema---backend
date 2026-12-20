from setuptools import setup

setup(
    name='amblema',
    author='BinauralDev',
    version='0.1',
    description='Services for amblema application',
    url='',
    python_requires='>=3.12',
    install_requires=[
        'Flask',
        'Flask-Cors',
        'mongoengine',
        'Flask-RESTful',
        'PyJWT',
        'Flask-JWT-Extended',
        'Flask-Bcrypt',
        'coverage',
        'marshmallow',
        'blinker',
        'click',
        'Flask-Compress',
        'Pillow',
        'gunicorn',
        'requests',
        'pytz',
    ]
)
