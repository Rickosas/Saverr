import requests
code = 'AHI_576c386f38423568536a69642d646364673264793367'
UA = {'user-agent': 'Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Mobile Safari/537.36', 'accept': 'image/avif,image/webp,image/*,*/*;q=0.8'}
for q in ['?revLabel=1&rendition=200x200_JPG&fileType=binary', '?revLabel=1&rendition=200x200_JPG', '?rendition=200x200_JPG',
          '?revLabel=1&rendition=200x200_JPG&fileType=binary&ext=.jpg', '?revLabel=1&rendition=200x200_PNG&fileType=binary', '']:
    r = requests.get('https://static.ah.nl/dam/product/' + code + q, headers=UA, timeout=20)
    print('P', q or '(niets)', r.status_code, r.headers.get('content-type'), r.headers.get('x-content-type-options'), len(r.content), r.content[:4])
