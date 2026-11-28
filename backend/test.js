
() => {
  document.querySelectorAll('.nex-som-badge, .nex-som-box').forEach(el => el.remove());
  const totalDomCount= document.querySelectorAll('*').length;
  const selectors = 'a[href], button, input:not([type="hidden"]), textarea, select, [role="button"], [role="link"], [onclick]';
  const rawElements = Array.from(document.querySelectorAll(selectors));
  const nodes = [];
  let idx = 1;
  
  for (const el of rawElements) {
      const rect = el.getBoundingClientRect();
      const style = window.getComputedStyle(el);
      if (
        rect.width < 10 || rect.height < 10 ||
        rect.bottom < 0 || rect.top > window.innerHeight ||
        rect.right < 0 || rect.left > window.innerWidth ||
        style.visibility === 'hidden' || style.display === 'none' || parseFloat(style.opacity) < 0.1
      ) continue;
      el.setAttribute('data-nex-id', String(idx));
      
      const box = document.createElement('div');
      box.className = 'nex-som-box';
      Object.assign(box.style, {
          position: 'fixed',
          left: `${rect.left}px`,
          top:  `${rect.top}px`,
        width:  `${rect.width}px`,
        height: `${rect.height}px`,
        border: '1.5px solid rgba(16, 185, 129, 0.8)',
        borderRadius: '4px',
        zIndex: 2147483646,
        pointerEvents: 'none'
      });
      document.body.appendChild(box);
      
      const badge = document.createElement('div');
      badge.className = 'nex-som-badge';
      badge.textContent = String(idx);
      Object.assign(badge.style, {
        position: 'fixed',
        left: `${Math.max(0, rect.left)}px`,
        top: `${Math.max(0, rect.top - 14)}px`,
        background: '#10b981',
        color: '#030712',
        fontFamily: 'monospace',
        fontSize: '10px',
        fontWeight: '800',
        padding: '0px 4px',
        borderRadius: '3px' ,
        boxShadow:'0 2px 6px rgba(0,0,0,0.6)',
        zIndex: 2147483647,
        pointerEvents: 'none'
         
      });
      document.body.appendChild(badge);
      
      const label = (
        el.innerText ||
        el.value ||
        el.getAttribute('placeholder') ||
        el.getAttribute('aria-label') ||
        el.getAttribute('title') ||
        ''
      ).replace(/\s+/g, ' ').trim().slice(0, 90);
      nodes.push({
          id:idx,
          tag: el.tagName.toLowerCase(),
          type: el.getAttribute('type') || '',
          text: label,
          href: (el.getAttribute('href') || '').slice(0, 100)
          
      });
      
      idx++;
      if (idx > 65) break;
    }
  const visibleText = document.body.innerText.replace(/\s+/g, ' ').trim().slice(0, 2200);
  return { totalDomCount, nodes, visibleText }; 
}                            