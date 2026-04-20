from setuptools import setup, find_packages

setup(
    name="hermes-linux-agent",
    version="1.0.0",
    packages=find_packages(),
    install_requires=["psutil>=5.9.0", "anthropic>=0.40.0"],
    entry_points={
        "console_scripts": [
            "hermes=hermes.main:main",
        ],
    },
    python_requires=">=3.11",
)
