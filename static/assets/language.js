(() => {
  const languages = [
    ['en','us','English'],['is','is','Íslenska'],['es','es','Español'],
    ['de','de','Deutsch'],['fr','fr','Français'],['pt','br','Português'],
    ['zh','cn','简体中文'],['ru','ru','Русский'],['ja','jp','日本語'],['tr','tr','Türkçe'],
    ['da','dk','Dansk'],['fi','fi','Suomi'],['nb','no','Norsk bokmål'],['uk','ua','Українська'],
    ['ar','sa','العربية'],['bn','bd','বাংলা'],['hi','in','हिन्दी'],['ur','pk','اردو']
  ];
  const menu = document.getElementById('languages');
  const toggle = menu.querySelector('summary');
  const url = new URL(location.href);
  const storageKey = 'codefalcon.lang';
  let choice = url.searchParams.get('lang');
  try { choice ||= localStorage.getItem(storageKey); } catch {}
  const [lang,flag,name] = languages.find(([code]) => code === choice) || languages[0];
  const flagURL = country => '/assets/flags/' + country + '.svg';
  toggle.querySelector('img').src = flagURL(flag);
  toggle.querySelector('span').textContent = lang.toUpperCase();
  toggle.title = name;
  for (const [code,country,label] of languages) {
    const button = document.createElement('button');
    button.type = 'button';
    button.lang = code;
    button.setAttribute('aria-pressed',code === lang);
    const img = new Image(20,15);
    img.alt = '';
    img.src = flagURL(country);
    button.append(img,label);
    button.onclick = () => {
      menu.open = false;
      try { localStorage.setItem(storageKey,code); } catch {}
      url.searchParams.set('lang',code);
      if (code !== lang) location.assign(url);
      else toggle.focus();
    };
    menu.querySelector('div').append(button);
  }
  document.addEventListener('click', e => { if (!menu.contains(e.target)) menu.open = false; });
  document.addEventListener('keydown', e => {
    if (e.key === 'Escape' && menu.open) { menu.open = false; toggle.focus(); }
  });
  if (lang === 'en') return;

  // Only process UI copy. Never send text, search queries or addresses off site.
  function apply(dict) {
    const t = key => Object.hasOwn(dict,key) ? dict[key] : key;
    document.documentElement.lang = lang;
    if (['ar','ur'].includes(lang)) document.documentElement.dir = 'rtl';
    toggle.setAttribute('aria-label',t('Language') + ': ' + name);
    for (const link of document.querySelectorAll('a[href^="/"]:not([href^="//"])')) {
      const next = new URL(link.href);
      next.searchParams.set('lang',lang);
      link.href = next;
    }
    function translate(s) {
      if (Object.hasOwn(dict,s)) return dict[s];
      let m = s.match(/^From the latest block .* across (\d+) chains\.$/);
      if (m) return t('From the latest block to a single output. Trace transactions and check wallet balances across {n} chains.').replace('{n}',m[1]);
      m = s.match(/^(\d+) (miners?|mining pools · Select a coin to open its dashboard\.)$/);
      if (m) return m[1]+' '+t(m[2]);
      for (const prefix of ['Balance:', 'Check the address. Supported:', 'Supported networks:']) {
        if (s.startsWith(prefix+' ')) return t(prefix)+s.slice(prefix.length);
      }
      m = s.match(/^Open ([A-Z0-9]+) dashboard →$/);
      if (m) return t('Open dashboard')+' · '+m[1]+' →';
      m = s.match(/^([A-Z0-9 +]+) (nodes?)$/);
      if (m) return m[1]+' '+t(m[2]);
      if (s.includes('XBTC') && Object.hasOwn(dict,s.replace('XBTC','XBT'))) return t(s.replace('XBTC','XBT')).replaceAll('XBT','XBTC');
      m = s.match(/^Points: (\d+), from (.+)$/);
      if (m) return t('Points:')+' '+m[1]+', '+t('from')+' '+m[2];
      return s;
    }
    const ignored = '#languages,script,style,code,pre,.brand,.coin-stack,.pool-head,.ticker,[data-coin],[data-mode] dt,[data-mode] button,.version,.price,.height,time';
    const attrs = ['alt','title','placeholder','aria-label'];
    function localize(node) {
      if (node.nodeType === Node.TEXT_NODE) {
        const key = node.data.trim();
        if (!key || node.parentElement?.closest(ignored)) return;
        const value = translate(key);
        if (value !== key) node.data = node.data.replace(key,()=>value);
      } else if (node.nodeType === Node.ELEMENT_NODE && !node.matches(ignored)) {
        for (const attr of attrs) {
          const key = node.getAttribute(attr);
          if (key && t(key) !== key) node.setAttribute(attr,t(key));
        }
        for (const child of node.childNodes) localize(child);
      }
    }
    // Full headings can change word order. Keep the highlighted part in em.
    for (const el of document.querySelectorAll('[data-heading]')) {
      const label = t(el.dataset.heading);
      const split = label.lastIndexOf(' ');
      const accent = document.createElement('em');
      accent.textContent = label.slice(split+1);
      el.replaceChildren(label.slice(0,split+1),accent);
    }
    localize(document.body);
    const observer = new MutationObserver(records => {
      observer.disconnect();
      for (const record of records) {
        if (record.type === 'childList') record.addedNodes.forEach(localize);
        else localize(record.target);
      }
      observe();
    });
    const observe = () => observer.observe(document.body,{subtree:true,childList:true,characterData:true,attributeFilter:attrs});
    observe();
  }
  fetch('/assets/lang/'+lang+'.json?v=150').then(r => {
    if (!r.ok) throw new Error('Dictionary unavailable');
    return r.json();
  }).then(apply).catch(() => {
    toggle.querySelector('img').src = flagURL('us');
    toggle.querySelector('span').textContent = 'EN';
    toggle.title = 'Language unavailable. Try again.';
  });
})();
