"""Generate committed static, localized core pages. No Python on deployed site."""
from html import escape
from pathlib import Path
import json
import posixpath
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
BASE = 'https://wdt.digital/'
REPO = 'https://github.com/0x0bug/windows-diagnostics-toolkit'
LANGUAGES = {
    'en': ('', 'English', 'en_US'),
    'ru': ('ru/', 'Русский', 'ru_RU'),
    'de': ('de/', 'Deutsch', 'de_DE'),
    'es': ('es/', 'Español', 'es_ES'),
    'fr': ('fr/', 'Français', 'fr_FR'),
    'pt-BR': ('pt-br/', 'Português (Brasil)', 'pt_BR'),
    'zh-CN': ('zh-cn/', '简体中文', 'zh_CN'),
    'ja': ('ja/', '日本語', 'ja_JP'),
}
ROUTES = {
    'home': '',
    'download': 'download/',
    'guides': 'cases/',
    'support': 'cases/windows-diagnostic-report-for-tech-support.html',
}
TECHNICAL_GUIDES = [
    'windows-diagnostic-report-for-tech-support.html',
    'windows-application-crashes.html',
    'windows-high-memory-usage.html',
    'windows-update-pending-reboot.html',
    'windows-disk-health-low-space.html',
    'windows-firewall-disabled.html',
    'windows-time-service-stopped.html',
    'windows-network-routes.html',
    'windows-compare-diagnostic-snapshots.html',
    'windows-investigate-unexpected-restart.html',
]
SELECTORS = ['System','Performance','Network','Security','Disk','Crashes,Events','Services','Updates,Time']
BOOT = 'irm https://wdt.digital/run.ps1 | iex'
ENGLISH = (ROOT / 'index.html').read_text(encoding='utf-8')
RELEASE_ZIP = re.search(r'https://github\.com/0x0bug/windows-diagnostics-toolkit/releases/download/[^"\s]+\.zip', ENGLISH).group()
RELEASE_TAG = RELEASE_ZIP.split('/')[-2]
RELEASE_FILE = RELEASE_ZIP.split('/')[-1]
RELEASE_NOTES = f'{REPO}/releases/tag/{RELEASE_TAG}'
CHECKSUM = re.search(r'\b[a-f0-9]{64}\b', ENGLISH).group()
USAGE = REPO + '/blob/main/docs/usage.md'
BOOT_SOURCE = REPO + '/blob/main/scripts/bootstrap/run.ps1'
NATIVE = ('Get-CimInstance Win32_OperatingSystem |\n'
          '  Select-Object Caption,Version,BuildNumber,LastBootUpTime\n'
          'Get-CimInstance Win32_ComputerSystem |\n'
          '  Select-Object Manufacturer,Model,TotalPhysicalMemory')
CHECK_CMD = f"$expected = '{CHECKSUM}'\n(Get-FileHash .\\{RELEASE_FILE} -Algorithm SHA256).Hash.ToLowerInvariant() -eq $expected"
SUPPORT_PS7 = 'pwsh -NoProfile -File .\\Invoke-WindowsDiagnostics.ps1 `\n  -All -PrivacyMode -ExportMarkdown'
SUPPORT_PS51 = 'powershell.exe -NoProfile -ExecutionPolicy Bypass `\n  -File .\\Invoke-WindowsDiagnostics.ps1 `\n  -All -PrivacyMode -ExportMarkdown'

def page_path(locale, route):
    return LANGUAGES[locale][0] + ROUTES[route]

def file_path(locale, route):
    p = page_path(locale, route)
    return ROOT / (p + 'index.html' if not p or p.endswith('/') else p)

def relative(source, destination):
    directory = source if source.endswith('/') else posixpath.dirname(source)
    result = posixpath.relpath(destination or '.', directory or '.')
    if not destination or destination.endswith('/'):
        result = result.rstrip('/') + '/'
    return result

def alternates(route):
    links = [f'<link rel="alternate" hreflang="{locale}" href="{BASE}{page_path(locale, route)}">' for locale in LANGUAGES]
    links.append(f'<link rel="alternate" hreflang="x-default" href="{BASE}{page_path("en", route)}">')
    return '\n'.join('  '+s for s in links)

def language_navigation(source, route, locale, label):
    links=[]
    for language, (_, name, _) in LANGUAGES.items():
        current=' aria-current="page"' if language == locale else ''
        href=relative(source,page_path(language,route))
        links.append(f'<a href="{href}" lang="{language}" hreflang="{language}"{current}>{escape(name)}</a>')
    return f'<nav class="locale-switch" aria-label="{escape(label)}"><span>{escape(label)}:</span> ' + ' '.join(links) + '</nav>'

def parse(locale):
    result={}
    p = ROOT / 'scripts/locales' / (LANGUAGES[locale][0].strip('/') + '.txt')
    for line in p.read_text(encoding='utf-8').splitlines():
        key, value=line.split('\t',1)
        if key in result or not value:
            raise ValueError(f'{p}: duplicate or empty {key}')
        result[key]=value
    for key,count in [('modules',8),('claims',3),('guide_cards',10),('questions',5)]:
        assert len(result[key].split('||')) == count, (locale,key)
        assert all(len(item.split('~'))==2 for item in result[key].split('||')), (locale,key)
    return result

def pairs(raw,key): return [item.split('~') for item in raw[key].split('||')]
def items(raw,key): return raw[key].split('||')
def code(s): return '<pre><code>'+escape(s)+'</code></pre>'
def ul(raw,key,tag='ul',cls=''):
    return '<'+tag+(' class="'+cls+'"' if cls else '')+'>'+''.join('<li>'+escape(x)+'</li>' for x in items(raw,key))+'</'+tag+'>'

def make_page(locale, route, raw):
    def t(key): return escape(raw[key])
    source=page_path(locale,route)
    def root(path): return relative(source,path)
    def local(r): return root(page_path(locale,r))
    def link(url,label,cls=''): return f'<a href="{escape(url)}"'+(f' class="{cls}"' if cls else '')+f'>{label}</a>'
    def other_guide(i):
        if i==0: return local('support')
        return root('cases/'+TECHNICAL_GUIDES[i])
    def example(): return link(root('sample-report/'),t('sample'))
    def command_block(command,target,primary=False):
        status=f'{target}-status'
        attrs= ' '.join(f'data-copy-{k}="{t(v)}"' for k,v in [('copied','copied'),('success','copy_ok'),('failure','copy_fail'),('empty','copy_empty')])
        copy=f'<button type="button" class="wbtn wbtn--mini" data-copy-target="{target}" data-copy-status="{status}" {attrs}>{t("copy")}</button>'
        cmd=f'<pre class="mono-block" id="{target}"><code>{escape(command)}</code></pre>'
        feedback=f'<span id="{status}" class="sr-only" role="status" aria-live="polite" aria-atomic="true"></span>'
        if primary:
            return f'<div class="command-bar">{cmd}{copy}</div>{feedback}'
        return f'<div class="panel article-command"><div class="panel-hd"><span class="ttl">PowerShell</span><span class="end">{copy}</span></div>{cmd}</div>{feedback}'
    def breadcrumbs():
        if route=='home': return ''
        return f'<div class="article breadcrumb">{link(local("home"),t("home"))}<span aria-hidden="true">/</span>{link(local("guides"),t("guides")) if route=="support" else t(route)}'+(f'<span aria-hidden="true">/</span>{t("title_support")}' if route=='support' else '')+'</div>'

    title,description=t('title_'+route),t('desc_'+route)
    canonical=BASE+source
    type_name={'home':'WebPage','download':'WebPage','guides':'CollectionPage','support':'TechArticle'}[route]
    data={'@context':'https://schema.org','@type':type_name,'name':raw['title_'+route],
          'description':raw['desc_'+route],'url':canonical,'inLanguage':locale,
          'isPartOf':{'@id':BASE+'#website'}}
    if route=='home':
        data['mainEntity']={'@id':BASE+'#software'}
    if route=='support':
        data['author']={'@type':'Person','name':'0x0bug','url':'https://github.com/0x0bug'}
    head=f'''<!doctype html>
<html lang="{locale}">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{title}</title>
  <meta name="description" content="{description}">
  <meta name="robots" content="index,follow,max-image-preview:large,max-snippet:-1">
  <meta name="theme-color" content="#05080b">
  <link rel="canonical" href="{canonical}">
{alternates(route)}
  <link rel="stylesheet" href="{root('assets/style.css')}">
  <link rel="icon" href="{root('assets/social-preview.svg')}" type="image/svg+xml">
  <script src="{root('assets/site.js')}" defer></script>
  <meta property="og:type" content="{'article' if route=='support' else 'website'}">
  <meta property="og:site_name" content="Windows Diagnostics Toolkit">
  <meta property="og:locale" content="{LANGUAGES[locale][2]}">
  <meta property="og:title" content="{title}">
  <meta property="og:description" content="{description}">
  <meta property="og:url" content="{canonical}">
  <meta property="og:image" content="{BASE}assets/social-preview.png">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="{title}">
  <meta name="twitter:description" content="{description}">
  <meta name="twitter:image" content="{BASE}assets/social-preview.png">
  <script type="application/ld+json">
{json.dumps(data,ensure_ascii=False,indent=2)}
  </script>
</head>
<body class="{'landing' if route=='home' else 'route-in'}">
<a class="skip-link" href="#main-content">{t("skip")}</a>
<header class="hdr" data-open="0">
  <nav class="hdr-in" aria-label="{t("nav")}">
    <a class="brand" href="{local('home')}"><span class="brand-mark" aria-hidden="true">WDT</span><span class="brand-name">Windows Diagnostics Toolkit</span></a>
    <button class="wnav-toggle" type="button" aria-expanded="false" aria-controls="site-nav" aria-label="{t('toggle')}">≡</button>
    <div class="wnav" id="site-nav">{link(local('home'),t('home'))}{link(local('guides'),t('guides'))}{link(local('download'),t('download'))}{link(REPO,'GitHub ↗','gh')}{link('#quick-start' if route=='home' else local('home')+'#quick-start',t('run'),'wbtn wbtn--primary nav-run')}</div>
  </nav>
</header>
{language_navigation(source,route,locale,raw['switch'])}
<main id="main-content">
'''
    footer=f'''</main>
<footer class="foot"><div class="foot-in"><span class="name">Windows Diagnostics Toolkit</span><span>{t('footer')}</span></div></footer>
</body>
</html>
'''
    def guide_card(i,cls='guide-card'):
        heading,desc=pairs(raw,'guide_cards')[i]
        suffix=f' ({t("english")})' if i else ''
        return f'<article class="{cls}"><h3>{escape(heading)}</h3><p>{escape(desc)}</p>{link(other_guide(i),t("open")+suffix+" ↗")}</article>'
    def module_rows():
        return ''.join(f'<article class="diagnostic-card"><h3>{escape(name)}</h3><p class="module-selector"><code>-Module {selector}</code></p><p>{escape(desc)}</p></article>' for (name,desc),selector in zip(pairs(raw,'modules'),SELECTORS))
    def faq():
        return ''.join(f'<details><summary><span class="q">?</span>{escape(q)}</summary><p>{escape(answer)}</p></details>' for q,answer in pairs(raw,'questions'))
    def zip_links(cls='release-links'):
        return f'<div class="{cls}">{link(RELEASE_ZIP,t("zip"),"wbtn")}{link(RELEASE_ZIP+".sha256",t("checksum"))}</div>'
    if route=='home':
        body=f'''  <div class="hero-shell"><section class="sec hero" id="wdt-hero" aria-labelledby="hero-title">
    <div class="hero-copy">{link(RELEASE_NOTES,escape(RELEASE_TAG)+' <span>'+t("release")+' ↗</span>',"release-badge")}
      <h1 class="h-display" id="hero-title">{t("hero_a")} <span>{t("hero_b")}</span></h1>
      <p class="lede">{t("hero_lead")}</p>
      <div class="hero-actions">{link("#quick-start",t("run")+" ↓","wbtn wbtn--primary")}{link(root("sample-report/"),t("sample")+" ↗","wbtn")}</div>
      <ul class="trust-line"><li>Windows 10 / 11</li><li>PowerShell 5.1 / 7+</li><li>{t("local")}</li></ul>
    </div>
    <figure class="hero-report panel real-shot"><div class="panel-hd"><span class="ttl">WDT</span><span class="end">{t("english")}</span></div><a href="{root("assets/tui-wide-real.png")}"><img width="1540" height="748" src="{root("assets/tui-wide-real.png")}" alt="{t('demo')} (WDT)"></a></figure>
  </section></div>
  <div class="band start-band"><section class="sec" id="quick-start" aria-labelledby="start-title">
    <h2 id="start-title">{t("quick")}</h2><div class="run-methods">
      <article class="panel run-method run-method--primary"><div class="panel-hd"><h3 class="ttl">{t("runps")}</h3><span class="end">{t("fast")}</span></div><div class="run-method-body">{command_block(BOOT,'quick-command',True)}<p class="warning-note"><span class="wtag" data-k="warn">[!]</span> {t("warn")}</p></div></article>
      <article class="panel run-method run-method--release"><div class="panel-hd"><h3 class="ttl">ZIP · {escape(RELEASE_TAG)}</h3><span class="end">{t("verified")}</span></div><div class="run-method-body"><p>{t("manual")}</p>{zip_links()}<p class="hash-value"><span class="wtag" data-k="ok">SHA-256</span> {CHECKSUM}</p></div></article>
    </div>
    <p class="note">{link(local("download"),t("more"))} · {link(BOOT_SOURCE,t("inspect"))}</p>
    <div class="run-details"><details><summary>{t("inspect")}</summary>{code("irm https://wdt.digital/run.ps1 -OutFile .\\wdt-run.ps1\nnotepad .\\wdt-run.ps1\n.\\wdt-run.ps1")}</details><details><summary>{t("release_integrity")}</summary>{code(CHECK_CMD)}<p>{t("integrity")}</p></details></div>
  </section></div>
  <section class="sec" id="try"><h2>{t("demo")}</h2><p class="lede">{t("demo_text")}</p><p>{link(root('')+'#try',t("demo_link")+" ↗","wbtn")}</p><div class="real-shots"><figure class="real-shot"><a href="{root('assets/tui-wide-real.png')}"><img src="{root('assets/tui-wide-real.png')}" width="1540" height="748" loading="lazy" decoding="async" alt="{t('demo')} · WDT"></a></figure><figure class="real-shot"><a href="{root('assets/tui-result-real.png')}"><img src="{root('assets/tui-result-real.png')}" width="1538" height="747" loading="lazy" decoding="async" alt="{t('sample')}"></a></figure></div></section>
  <div class="band"><section class="sec automation"><div><h2>{t("automation")}</h2><p class="lede">{t("automation_intro")}</p></div>{code(".\\Invoke-WindowsDiagnostics.ps1 -All -PrivacyMode -ExportMarkdown\n.\\Invoke-WindowsDiagnostics.ps1 -Module System,Network -OutputDirectory .\\Reports")}<nav class="automation-links">{link(USAGE,t("usage"))}{link(USAGE+'#structured-snapshots-and-offline-comparison',t('compare'))}{link(USAGE+'#incident-investigation-by-symptom-and-time',t('incident'))}</nav></section></div>
  <section class="sec" id="checks"><h2>{t("checks")}</h2><div class="diagnostic-grid">{module_rows()}</div></section>
  <section class="sec findings"><div><h2>{t("summary")}</h2><p class="lede">{t("summary_text")}</p><p class="note">{link(USAGE+'#findings-and-exit-codes',t('classification'))}</p></div>{ul(raw,'summary_items','ul','list findings-list')}</section>
  <div class="band" id="privacy"><section class="sec split"><div><h2>{t("privacy")}</h2><p class="prose">{t("privacy_intro")}</p><dl class="claims">{''.join(f'<div class="claim"><dt><span class="wtag" data-k="ok">[x]</span> {escape(name)}</dt><dd>{escape(desc)}</dd></div>' for name,desc in pairs(raw,'claims'))}</dl></div><div><div class="diff"><div><pre>ComputerName : <span class="was">DESKTOP-4F1QK</span>
UserName     : <span class="was">user.example</span>
IPv4Address  : <span class="was">192.0.2.24</span>
MacAddress   : <span class="was">00-00-5E-00-53-01</span></pre></div><div><pre>ComputerName : <span class="now">&lt;HOST-1&gt;</span>
UserName     : <span class="now">&lt;USER-1&gt;</span>
IPv4Address  : <span class="now">&lt;IP-1&gt;</span>
MacAddress   : <span class="now">&lt;MAC-1&gt;</span></pre></div></div><p class="warning-note"><span class="wtag" data-k="warn">[!]</span> {t("privacy_warning")}</p></div></section></div>
  <section class="sec" id="guides"><div class="sec-hd"><h2>{t("guides")}</h2>{link(local("guides"),t("all_guides")+" ↗")}</div><p class="note">{t("guide_notice")}</p><div class="guide-grid">{''.join(guide_card(i) for i in [0,2,1,8,9,7])}</div></section>
  <div class="band"><section class="sec" id="faq"><h2>{t("faq")}</h2><div class="faq">{faq()}</div></section></div>
  <section class="sec trust-block"><div><h2>{t("trust")}</h2><p>{t("trust_text")}</p></div><nav class="trust-links">{''.join(link(url,escape(label)) for url,label in zip([REPO,RELEASE_NOTES,REPO+'/actions',REPO+'/blob/main/SECURITY.md',REPO+'/issues/new/choose'],items(raw,'trust_links')))}</nav></section>
  <section class="sec"><div class="cta"><h2>{t("run")}</h2><div class="row">{link("#quick-start",t("run"),"wbtn wbtn--primary")}{link(local("download"),t("download"),"wbtn")}</div></div></section>
'''
    elif route=='download':
        body=f'''<article class="article">
  <h1>{t("title_download")}</h1><p class="lead">{t("download_lead")}</p>
  <p class="article-meta">{link(RELEASE_NOTES,escape(RELEASE_TAG)+' ('+t("beta")+')')} · MIT</p>
  <h2 id="quick-start">{t("runps")}</h2><p>{t("download_fast")}</p>{command_block(BOOT,'article-command')}
  <div class="callout">{t("download_warn")}</div>
  <p>{link(BOOT_SOURCE,t("inspect"))} · {link(local("home")+"#quick-start",t("quick"))}</p>
  <h2>{t("verified")}</h2>{zip_links("actions")}<p>{t("download_verify")}</p>{code(CHECK_CMD)}<p>{t("integrity")}</p>
  <h2>{t("download_local")}</h2><p>{t("download_extract")}</p>{code(".\\Invoke-WindowsDiagnostics.ps1")}
  <p>{t("download_cli")}</p>{code(".\\Invoke-WindowsDiagnostics.ps1 -All -PrivacyMode -NoExternalNetworkTests -ExportMarkdown")}
  <p>{t("download_policy")}</p><h2>{t("download_next")}</h2><div class="related-links">{example()}{link(local("support"),t("title_support"))}{link(local("guides"),t("guides"))}{link(RELEASE_NOTES,t("release"))}</div>
</article>
'''
    elif route=='guides':
        body=f'''<section class="sec route-in"><h1 class="h-display library-title">{t("title_guides")}</h1>
<p class="lede">{t("guide_intro")}</p><p class="note">{t("guide_notice")}</p><div class="guide-grid">{''.join(guide_card(i) for i in range(10))}</div><p class="note"><span class="wtag" data-k="warn">[!]</span> {t("privacy_warning")}</p></section>
'''
    else:
        body=f'''{breadcrumbs()}<article class="article">
<h1>{t("title_support")}</h1><p class="lead">{t("support_intro")}</p>
<p class="article-meta">{link(RELEASE_NOTES,escape(RELEASE_TAG)+' ('+t("beta")+')')} · Privacy Mode</p>
<h2 id="run">1. {t("support_run")}</h2><p>{t("support_run_text")} {link(local("download"),t("download"))}</p>{command_block(SUPPORT_PS7,"article-command")}
<p id="windows-powershell-51"><strong>Windows PowerShell 5.1</strong></p>{code(SUPPORT_PS51)}<p>{t("support_bypass")}</p>
<h2 id="contents">2. {t("support_contents")}</h2><p>{t("summary_text")}</p><div class="diagnostic-grid">{module_rows()}</div>
<h2 id="review">3. {t("support_read")}</h2>{ul(raw,"support_read_items","ol")}{example()}<p>{link(other_guide(8),t("compare"))}</p>
<h2 id="privacy">4. {t("support_privacy")}</h2><p>{t("support_privacy_text")}</p>{ul(raw,"support_privacy_items","ul","checklist")}<div class="callout">{t("support_raw")}</div>
<h2 id="support">5. {t("support_attach")}</h2>{ul(raw,"support_attach_items")}
<h2>{t("support_limits")}</h2><p>{t("support_limits_text")}</p>
<h2>{t("support_native")}</h2><p>{t("support_native_text")}</p>{code(NATIVE)}<p>{t("support_native_interpret")}</p><p>{link("https://learn.microsoft.com/en-us/powershell/scripting/samples/collecting-information-about-computers?view=powershell-5.1",t("support_ms"))}</p>
<h2>{t("guides")}</h2><div class="related-links">{''.join(link(other_guide(i),escape(pairs(raw,'guide_cards')[i][0])+' ('+t('english')+')') for i in [1,2,3,7])}{link(local("guides"),t("all_guides"))}</div><div class="actions">{link(local("download"),t("download"),"button primary")}{example()}</div></article>
'''
    return head+body+footer

def update_english(route):
    p=file_path('en',route)
    source=p.read_text(encoding='utf-8')
    source=re.sub(r'\n  <!-- hreflang:start -->.*?<!-- hreflang:end -->','',source,flags=re.S)
    source=re.sub(r'\n<!-- locale-nav:start -->.*?<!-- locale-nav:end -->','',source,flags=re.S)
    source=re.sub(r'(<link rel="canonical"[^>]+>)',r'\1\n  <!-- hreflang:start -->\n'+alternates(route)+'\n  <!-- hreflang:end -->',source,count=1)
    selector=language_navigation(page_path('en',route),route,'en','Website language')
    source=source.replace('</header>','</header>\n<!-- locale-nav:start -->\n'+selector+'\n<!-- locale-nav:end -->',1)
    return source

def write_or_check(path,content,check):
    if check:
        if not path.is_file() or path.read_text(encoding='utf-8')!=content:
            raise SystemExit(f'Stale generated page: {path.relative_to(ROOT)}')
    else:
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_text(content,encoding='utf-8',newline='\n')

def main():
    check = '--check' in sys.argv
    for route in ROUTES:
        write_or_check(file_path('en',route),update_english(route),check)
    for locale in LANGUAGES:
        if locale=='en':continue
        raw=parse(locale)
        for route in ROUTES:
            write_or_check(file_path(locale,route),make_page(locale,route,raw),check)
    print(f'{"Verified" if check else "Generated"} 28 localized pages and four reciprocal English language selectors.')

if __name__=='__main__':
    main()
