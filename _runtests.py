import sys, os
sys.path.insert(0, os.getcwd())
sys.path.insert(0, os.path.abspath(os.path.join(os.getcwd(), '..', '..', 'shim')))
import pytest
sys.exit(pytest.main(['-q', '-p', 'no:cacheprovider'] + sys.argv[1:]))
