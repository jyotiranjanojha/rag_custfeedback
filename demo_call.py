import json
from main import SummarizeRequest, summarize

if __name__ == '__main__':
    req = SummarizeRequest(batch_id=1, max_reviews=5)
    res = summarize(req)
    print(json.dumps(res, indent=2))
