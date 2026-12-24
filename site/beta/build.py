"""Build site/index.html (Beta layout) from the files in site/beta/.

  python3 site/beta/build.py

head.html  page head and CSS
body.html  page markup: Today, game page, sport tabs, How the model works
app.js     Today, game verdicts, starter scenarios, routing
bets.js    betting plan tab (reads betplan.json, written by betting/plan.py)
reuse.js   the v1.0 render functions that the How the model works tabs still use
"""
import os
D=os.path.dirname(os.path.abspath(__file__))
rd=lambda f:open(os.path.join(D,f),encoding='utf-8').read()
out=rd('head.html')+rd('body.html')+"<script>\n"+rd('app.js')+"\n"+rd('reuse.js')+"\n"+rd('bets.js')+"\n}\n</script>\n</body>\n</html>\n"
open(os.path.join(D,'..','index.html'),'w',encoding='utf-8').write(out)
print('wrote site/index.html',len(out.encode()),'bytes')
