# make tests run from the project root so relative paths like K8s/raw/... work
import os

os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
