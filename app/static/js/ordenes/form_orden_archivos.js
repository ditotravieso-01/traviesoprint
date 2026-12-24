(function(){
    'use strict';
    var META = {};
    try { (window.FORM_ORDEN.productos || []).forEach(function(p){ META[String(p.id)] = p; }); } catch(e){}

    var LINEAS_EDIT = [];
    (window.FORM_ORDEN.archivos || []).forEach(function(a){ LINEAS_EDIT.push(a); });

    var CORTE = 20, MESA = 2, PAD = 90;

    function num(v){
        var n = parseFloat(String(v == null ? '' : v).replace(',', '.'));
        return isFinite(n) ? n : 0;
    }

    function valOr(el, fb){
        if (el && el.value !== undefined && String(el.value).trim() !== '') return el.value;
        return fb;
    }

    function chkOr(el, fb){
        if (el) return !!el.checked;
        return !!fb;
    }

    function meta(sel){
        var o = sel.options[sel.selectedIndex];
        if (o && o.value) return META[String(o.value)] || null;
        for (var i=0;i<LINEAS_EDIT.length;i++){
            if (LINEAS_EDIT[i].sel === sel.name && LINEAS_EDIT[i].pid) return META[String(LINEAS_EDIT[i].pid)] || null;
        }
        return null;
    }

    function editData(sel){
        for (var i=0;i<LINEAS_EDIT.length;i++){
            if (LINEAS_EDIT[i].sel === sel.name) return LINEAS_EDIT[i];
        }
        return null;
    }

    function isHoja(m){ return !!m && m.formato === 'hoja'; }
    function mainRow(sel){ return sel.closest('tr'); }
    function panel(sel){
        var r = mainRow(sel); if (!r) return null;
        var n = r.nextElementSibling;
        while (n && n.tagName === 'TR'){
            if (n.querySelector('select[name="productos_ids[]"], select[name^="producto_"]')) break;
            if (n.querySelector('input[name*="ancho_util"]')) return n;
            n = n.nextElementSibling;
        }
        return null;
    }
    function pick(scope, sels){
        for (var i=0;i<sels.length;i++){
            var el = scope.querySelector(sels[i]);
            if (el) return el;
        }
        return null;
    }

    function inputs(sel){
        var p = panel(sel), r = mainRow(sel);
        if (!p || !r) return null;
        var ed = editData(sel) || {};
        return {
            p:p,
            r:r,
            ed:ed,
            ancho: pick(p, [
                'input[name="ancho_etiqueta[]"]',
                'input[name^="ancho_etiqueta_edit_"]',
                'input[name^="ancho_etiqueta_edit["]',
                'input[name*="ancho_etiqueta"]'
            ]),
            alto: pick(p, [
                'input[name="alto_etiqueta[]"]',
                'input[name^="alto_etiqueta_edit_"]',
                'input[name^="alto_etiqueta_edit["]',
                'input[name*="alto_etiqueta"]'
            ]),
            precio: pick(p, [
                'input[name="precio_etiqueta[]"]',
                'input[name^="precio_etiqueta_edit_"]',
                'input[name^="precio_etiqueta_edit["]',
                'input[name*="precio_etiqueta"]'
            ]),
            util: pick(p, [
                'input[name="ancho_util_override[]"]',
                'input[name^="ancho_util_override_edit_"]',
                'input[name^="ancho_util_override_edit["]',
                'input[name*="ancho_util_override"]'
            ]),
            mesa: pick(p, [
                'input[type="checkbox"][name="mesa_etiqueta[]"]',
                'input[type="checkbox"][name^="mesa_etiqueta_edit_"]',
                'input[type="checkbox"][name^="mesa_etiqueta_edit["]',
                'input[type="checkbox"][name*="mesa_etiqueta"]'
            ]),
            girar: pick(p, [
                'input[type="checkbox"][name="girar_etiqueta[]"]',
                'input[type="checkbox"][name^="girar_etiqueta_edit_"]',
                'input[type="checkbox"][name^="girar_etiqueta_edit["]',
                'input[type="checkbox"][name*="girar_etiqueta"]'
            ]),
            auto: pick(p, [
                'input[type="checkbox"][name="auto_girar_etiqueta[]"]',
                'input[type="checkbox"][name^="auto_girar_etiqueta_edit_"]',
                'input[type="checkbox"][name^="auto_girar_etiqueta_edit["]',
                'input[type="checkbox"][name*="auto_girar_etiqueta"]'
            ]),
            cant: pick(r, [
                'input[name="cantidades[]"]',
                'input[name^="cantidad_"]',
                'input[name^="cantidad["]',
                'input[name*="cantidad"]'
            ]),
            unidad: pick(r, [
                'select[name="unidades[]"]',
                'select[name^="unidad_"]',
                'select[name^="unidad["]',
                'select[name*="unidad"]'
            ])
        };
    }

    var RESTAURANDO = false;
    function restoreEdit(){
        for (var i=0;i<LINEAS_EDIT.length;i++){
            var e = LINEAS_EDIT[i];
            if (!e.pid) continue;
            var sel = document.querySelector('select[name="' + e.sel + '"]');
            if (!sel) continue;
            if (String(sel.value) !== String(e.pid)){
                var has = false;
                for (var k=0;k<sel.options.length;k++){
                    if (String(sel.options[k].value) === String(e.pid)){ has = true; break; }
                }
                if (has){
                    sel.value = String(e.pid);
                    RESTAURANDO = true;
                    try { sel.dispatchEvent(new Event('change', { bubbles:true })); }
                    finally { RESTAURANDO = false; }
                }
            }
        }
    }

    function compute(L, m){
        var ed = L.ed || {};

        var w = num(m.ancho_util_hoja) || 0.96;
        var a = num(m.area_por_hoja) || 0.44;
        var largo = a / w;
        var utilMM = w*1000 - 2*CORTE;
        var largoMM = largo*1000;
        var largo1m2 = 1000 / w;

        var aw = num(valOr(L.ancho, ed.ancho));
        var ah = num(valOr(L.alto, ed.alto));

        var mesaFallback = (ed.mesa === undefined || ed.mesa === null) ? true : ed.mesa;
        var add = chkOr(L.mesa, mesaFallback) ? MESA : 0;

        function lay(x,y){
            var cw = x*10+add, ch = y*10+add;
            return {
                cols: cw>0?Math.floor(utilMM/cw):0,
                filas: ch>0?Math.floor(largoMM/ch):0,
                filM2: ch>0?Math.floor(largo1m2/ch):0,
                cw:cw,
                ch:ch
            };
        }

        var autoFallback = (ed.auto === undefined || ed.auto === null) ? true : ed.auto;
        var girarFallback = (ed.girar === undefined || ed.girar === null) ? false : ed.girar;

        var auto = chkOr(L.auto, autoFallback);
        var girar = chkOr(L.girar, girarFallback);

        var rot=false, b;
        if (aw<=0 || ah<=0) b={cols:0,filas:0,filM2:0,cw:0,ch:0};
        else {
            var n=lay(aw,ah), g=lay(ah,aw);
            if (auto){
                if (g.cols*g.filM2 > n.cols*n.filM2){ b=g; rot=true; }
                else b=n;
            } else if (girar){
                b=g; rot=true;
            } else b=n;
        }

        var etiqHoja = b.cols*b.filas;
        var cant = num(valOr(L.cant, ed.cant));
        var uni = (L.unidad && L.unidad.value) ? L.unidad.value : (ed.unidad || 'm2');

        var hojas=1, filasUlt=b.filas, nEtiq=etiqHoja, filasTot=b.filas, resto=0, areaFact=cant;
        if (etiqHoja>0 && cant>0){
            if (uni==='unidades'){
                hojas = Math.ceil(cant/etiqHoja);
                resto = cant - (hojas-1)*etiqHoja;
                filasUlt = Math.ceil(resto/b.cols);
                nEtiq = (hojas-1)*etiqHoja + filasUlt*b.cols;
                filasTot = (hojas-1)*b.filas + filasUlt;
                areaFact = hojas*a;
            } else {
                hojas = Math.ceil(cant*2);
                filasUlt = b.filas;
                nEtiq = hojas*etiqHoja;
                filasTot = hojas*b.filas;
                areaFact = cant;
            }
        }

        var material = hojas*a;
        var areaUtil = (utilMM/1000)*largo*hojas;
        var areaEtiq = nEtiq*(b.cw/1000)*(b.ch/1000);
        var merma = Math.max(0, areaUtil-areaEtiq);
        var pct = areaUtil>0 ? merma/areaUtil*100 : 0;
        var filasLibres = hojas*b.filas - filasTot;

        var precio = num(valOr(L.precio, ed.precio)) || 10;
        var costo = Math.round(Math.round(areaFact*10)/10*precio*100)/100;

        return {
            w:w,
            a:a,
            largo:largo,
            utilMM:utilMM,
            cols:b.cols,
            filas:b.filas,
            cw:b.cw,
            ch:b.ch,
            rot:rot,
            etiqHoja:etiqHoja,
            hojas:hojas,
            filasUlt:filasUlt,
            filasTot:filasTot,
            filasLibres:filasLibres,
            resto:resto,
            nEtiq:nEtiq,
            areaFact:areaFact,
            material:material,
            merma:merma,
            pct:pct,
            costo:costo,
            cant:cant,
            uni:uni,
            ok:etiqHoja>0
        };
    }

    function rowsEnHoja(C,i){ return (i===C.hojas-1)?C.filasUlt:C.filas; }
    function setText(el,t){ if(el && el.textContent!==t) el.textContent=t; }

    function statLabels(p){
        var want={'ETIQUETAS PRODUCIDAS':'prod','ÁREA SOLICITADA':'area','MATERIAL CONSUMIDO':'mat',
                  'COSTO ESTIMADO':'costo','MERMA OPERATIVA':'merma'};
        var out={};
        p.querySelectorAll('div,span,small,label,p').forEach(function(el){
            if(el.children.length) return;
            var t=(el.textContent||'').trim().toUpperCase();
            if(want[t] && !out[want[t]]) out[want[t]]=el;
        });
        return out;
    }

    function setStat(lbl,val,sub,color){
        if(!lbl) return;
        var k=lbl.parentElement.children;
        setText(k[1],val); setText(k[2],sub);
        if(color && k[1]) k[1].style.color=color;
    }

    function extraCards(p,labels,C){
        if(!labels.prod) return;
        var row=labels.prod.parentElement.parentElement;
        var cards=row.querySelectorAll('[data-uvj-card]');
        if(!cards.length){
            for(var i=0;i<2;i++){
                var c=labels.prod.parentElement.cloneNode(true);
                c.setAttribute('data-uvj-card', i===0?'hoja':'hojas');
                row.appendChild(c);
            }
            cards=row.querySelectorAll('[data-uvj-card]');
        }
        var c0=cards[0].children, c1=cards[1].children;
        setText(c0[0],'ETIQUETAS / HOJA'); setText(c0[1],String(C.etiqHoja));
        setText(c0[2], C.cols+' × '+C.filas+' capacidad por hoja'+(C.rot?' · girada':''));
        setText(c1[0],'HOJAS (PAÑOS)'); setText(c1[1],String(C.hojas));
        setText(c1[2], C.uni==='unidades'
            ? ('1 m² = 2 hojas · última hoja: '+C.filasUlt+' fila'+(C.filasUlt===1?'':'s'))
            : ('1 m² = 2 hojas · '+C.a.toFixed(2)+' m² c/hoja'));
        if(c0[1]) c0[1].style.color='#a8854f';
        if(c1[1]) c1[1].style.color='#10b981';
    }

    function overrideDist(p,C){
        var hdr=null;
        var all=p.querySelectorAll('div,span,h5,h6,p,b,strong');
        for(var i=0;i<all.length;i++){
            var el=all[i];
            var t=(el.textContent||'').trim().toUpperCase();
            if(t.indexOf('DISTRIBUCIÓN POR PAÑO')===0 || t.indexOf('DISTRIBUCION POR PANO')===0 || t.indexOf('DISTRIBUCIÓN POR')===0 || t.indexOf('DISTRIBUCION POR')===0){
                if(el.children.length===0 || !hdr) hdr=el;
                if(el.children.length===0) break;
            }
        }
        if(!hdr) return;
        if(hdr.dataset.uvjOrig===undefined) hdr.dataset.uvjOrig=hdr.textContent;
        setText(hdr,'DISTRIBUCIÓN POR HOJA · TOTAL '+C.nEtiq+' ETIQUETAS');

        var box=hdr.nextElementSibling;
        if(!box){ box=document.createElement('div'); hdr.parentElement.appendChild(box); }
        if(box.dataset.uvjOrig===undefined) box.dataset.uvjOrig=box.innerHTML;
        box.classList.add('uvj-dist');

        var html='';
        for(var i=0;i<C.hojas;i++){
            var rows=rowsEnHoja(C,i);
            html+='<span class="uvj-dist-chip">Hoja '+(i+1)+' · '+(rows*C.cols)+' etiq · '+C.cols+'×'+rows+'</span>';
        }
        if(box.innerHTML!==html) box.innerHTML=html;
    }

    function restoreDist(p){
        p.querySelectorAll('div,span,h5,h6,p,b,strong').forEach(function(el){
            if(el.dataset && el.dataset.uvjOrig!==undefined){
                el.textContent=el.dataset.uvjOrig;
                delete el.dataset.uvjOrig;
            }
        });
        p.querySelectorAll('.uvj-dist').forEach(function(box){
            if(box.dataset.uvjOrig!==undefined){
                box.innerHTML=box.dataset.uvjOrig;
                delete box.dataset.uvjOrig;
            }
            box.classList.remove('uvj-dist');
        });
    }

    function strip(sel,C){
        var td=sel.closest('td')||sel.parentElement;
        var s=td.querySelector('.uvj-strip');
        if(!s){ s=document.createElement('div'); s.className='uvj-strip'; td.appendChild(s); }
        var pill=C.ok?'<span class="uvj-pill">'+C.hojas+' hoja'+(C.hojas===1?'':'s')+'</span>'
                     :'<span class="uvj-pill bad">no cabe en la hoja</span>';
        var html='<b>UVJ</b> '+pill+
            ' <span><b>'+C.etiqHoja+'</b> etiq/hoja ('+C.cols+'×'+C.filas+(C.rot?', girada':'')+')</span>'+
            ' <span><b>'+C.nEtiq+'</b> etiq totales</span>'+
            ' <span><b>'+C.material.toFixed(2)+'</b> m² reales / <b>'+C.areaFact.toFixed(2)+'</b> m² facturados</span>'+
            ' <span>hoja '+C.w.toFixed(2)+' × '+C.largo.toFixed(2)+' m</span>';
        if(C.ok && C.filasLibres>0) html+=' <span class="uvj-pill warn">'+C.filasLibres+' fila'+(C.filasLibres===1?'':'s')+' libre'+(C.filasLibres===1?'':'s')+' en última hoja</span>';
        if(s.innerHTML!==html) s.innerHTML=html;
    }

    function sheetSVG(C,idx,zoom,panx,pany,nums){
        var W=C.w*1000,H=C.largo*1000,bw=W+2*PAD,bh=H+2*PAD;
        var vw=bw/zoom,vh=bh/zoom;
        var vx=-PAD+(bw-vw)/2+panx, vy=-PAD+(bh-vh)/2+pany;
        var rows=rowsEnHoja(C,idx), usedH=rows*C.ch;
        var s='<svg xmlns="http://www.w3.org/2000/svg" viewBox="'+vx+' '+vy+' '+vw+' '+vh+'">';
        s+='<rect x="'+vx+'" y="'+vy+'" width="'+vw+'" height="'+vh+'" fill="#fbfaf7"/>';
        s+='<rect x="0" y="0" width="'+W+'" height="'+H+'" fill="#fdfaf3" stroke="#1c1c1e" stroke-width="3"/>';
        s+='<rect x="0" y="0" width="'+CORTE+'" height="'+H+'" fill="#eceae4"/>';
        s+='<rect x="'+(W-CORTE)+'" y="0" width="'+CORTE+'" height="'+H+'" fill="#eceae4"/>';
        if(H-usedH>1){
            s+='<rect x="'+CORTE+'" y="'+usedH+'" width="'+C.utilMM+'" height="'+(H-usedH)+'" fill="#f3ede1"/>';
            s+='<line x1="'+CORTE+'" y1="'+usedH+'" x2="'+(W-CORTE)+'" y2="'+usedH+'" stroke="#c9b98f" stroke-width="2" stroke-dasharray="14 10"/>';
            var fr=C.filas-rows;
            if(fr>0) s+='<text x="'+(W/2)+'" y="'+(usedH+(H-usedH)/2+10)+'" font-family="Inter,sans-serif" font-size="26" font-weight="700" fill="#a08a5f" text-anchor="middle">'+fr+' fila'+(fr===1?'':'s')+' libre'+(fr===1?'':'s')+' · sin imprimir</text>';
        }
        for(var r=0;r<rows;r++){
            for(var c=0;c<C.cols;c++){
                var x=CORTE+c*C.cw,y=r*C.ch;
                s+='<rect x="'+(x+1.5)+'" y="'+(y+1.5)+'" width="'+(C.cw-3)+'" height="'+(C.ch-3)+'" rx="5" fill="#f7e8c3" stroke="#d8b567" stroke-width="2"/>';
                if(nums){
                    var fs=Math.min(C.cw,C.ch)*0.30;
                    s+='<text x="'+(x+C.cw/2)+'" y="'+(y+C.ch/2+fs*0.35)+'" font-family="Inter,sans-serif" font-size="'+fs+'" fill="#8a6b3c" text-anchor="middle">'+(r+1)+'-'+(c+1)+'</text>';
                }
            }
        }
        s+='<line x1="0" y1="-22" x2="'+W+'" y2="-22" stroke="#a8854f" stroke-width="2"/>';
        s+='<text x="'+(W/2)+'" y="-34" font-family="Inter,sans-serif" font-size="30" font-weight="700" fill="#1c1c1e" text-anchor="middle">'+C.w.toFixed(2)+' m</text>';
        s+='<line x1="-22" y1="0" x2="-22" y2="'+H+'" stroke="#a8854f" stroke-width="2"/>';
        s+='<text x="-34" y="'+(H/2)+'" font-family="Inter,sans-serif" font-size="30" font-weight="700" fill="#1c1c1e" text-anchor="middle" transform="rotate(-90 -34 '+(H/2)+')">'+C.largo.toFixed(2)+' m</text>';
        s+='<text x="'+(W/2)+'" y="'+(H+52)+'" font-family="Inter,sans-serif" font-size="28" font-weight="700" fill="#a8854f" text-anchor="middle">Hoja '+(idx+1)+' de '+C.hojas+' · '+(rows*C.cols)+' etiq en esta hoja · '+(C.rot?'girada 90°':'normal')+' · '+C.cols+'×'+rows+'</text>';
        s+='</svg>';
        return s;
    }

    function overlay(L){
        var cv=L.p.querySelector('canvas'); if(!cv) return null;
        var box=cv.parentElement;
        var ov=box.querySelector(':scope > .uvj-ov');
        if(!ov){
            box.style.position='relative';
            ov=document.createElement('div'); ov.className='uvj-ov';
            ov.innerHTML=
                '<div class="uvj-ov-head"><span class="uvj-ov-title">Hojas UVJ</span><span class="uvj-ori">normal</span><div class="uvj-tabs"></div></div>'+
                '<div class="uvj-ov-body"></div>'+
                '<div class="uvj-ov-foot">'+
                    '<span class="uvj-leg"><i style="background:#f7e8c3"></i>Etiqueta</span>'+
                    '<span class="uvj-leg"><i style="background:#eceae4"></i>Margen corte</span>'+
                    '<span class="uvj-leg"><i style="background:#f3ede1"></i>Filas libres</span>'+
                    '<span class="uvj-zoom"><button type="button" class="uvj-btn" data-z="out">−</button>'+
                    '<input type="range" min="0.6" max="6" step="0.1" value="1">'+
                    '<button type="button" class="uvj-btn" data-z="in">+</button><span>1.0x</span></span>'+
                    '<button type="button" class="uvj-btn" data-z="fit">Ajustar</button>'+
                    '<button type="button" class="uvj-btn gold" data-x="png">Exportar PNG</button>'+
                '</div>';
            box.appendChild(ov);
            ov.dataset.sheet='0'; ov.dataset.zoom='1'; ov.dataset.px='0'; ov.dataset.py='0';
            var body=ov.querySelector('.uvj-ov-body');
            var range=ov.querySelector('input[type=range]');
            range.addEventListener('input',function(){ ov.dataset.zoom=range.value; ov._dirty=true; paint(ov); });
            ov.querySelectorAll('[data-z]').forEach(function(b){
                b.addEventListener('click',function(){
                    var z=parseFloat(ov.dataset.zoom);
                    if(b.dataset.z==='in') z=Math.min(6,z*1.25);
                    else if(b.dataset.z==='out') z=Math.max(0.6,z/1.25);
                    else { z=1; ov.dataset.px='0'; ov.dataset.py='0'; }
                    ov.dataset.zoom=String(z); range.value=z; ov._dirty=true; paint(ov);
                });
            });
            var drag=null;
            body.addEventListener('pointerdown',function(e){
                drag={x:e.clientX,y:e.clientY,px:parseFloat(ov.dataset.px),py:parseFloat(ov.dataset.py)};
                body.classList.add('drag'); body.setPointerCapture(e.pointerId);
            });
            body.addEventListener('pointermove',function(e){
                if(!drag) return;
                var C=ov._C; if(!C) return;
                var mmPerPx=((C.w*1000+2*PAD)/parseFloat(ov.dataset.zoom))/body.clientWidth;
                ov.dataset.px=String(drag.px+(e.clientX-drag.x)*mmPerPx);
                ov.dataset.py=String(drag.py+(e.clientY-drag.y)*mmPerPx);
                ov._dirty=true; paint(ov);
            });
            body.addEventListener('pointerup',function(){ drag=null; body.classList.remove('drag'); });
            ov.querySelector('.uvj-tabs').addEventListener('click',function(e){
                var t=e.target.closest('.uvj-tab'); if(!t) return;
                ov.dataset.sheet=t.dataset.i; ov._dirty=true; paint(ov);
            });
            ov.querySelector('[data-x="png"]').addEventListener('click',function(){
                var C=ov._C; if(!C) return;
                var svg=body.querySelector('svg'); if(!svg) return;
                var xml=new XMLSerializer().serializeToString(svg);
                var img=new Image();
                img.onload=function(){
                    var scale=2, bw=C.w*1000+2*PAD, bh=C.largo*1000+2*PAD;
                    var cv2=document.createElement('canvas');
                    cv2.width=bw*scale; cv2.height=bh*scale;
                    var ctx=cv2.getContext('2d');
                    ctx.fillStyle='#fbfaf7'; ctx.fillRect(0,0,cv2.width,cv2.height);
                    ctx.drawImage(img,0,0,cv2.width,cv2.height);
                    var a=document.createElement('a');
                    a.download='UVJ_hoja_'+(parseInt(ov.dataset.sheet,10)+1)+'.png';
                    a.href=cv2.toDataURL('image/png'); a.click();
                };
                img.src='data:image/svg+xml;charset=utf-8,'+encodeURIComponent(xml);
            });
        }
        return ov;
    }

    function paint(ov){
        var C=ov._C; if(!C) return;
        var body=ov.querySelector('.uvj-ov-body');
        var tabs=ov.querySelector('.uvj-tabs');
        var idx=Math.min(parseInt(ov.dataset.sheet,10)||0,C.hojas-1);
        ov.dataset.sheet=String(idx);
        var sig=[C.cols,C.filas,C.filasUlt,C.hojas,C.etiqHoja,C.nEtiq,C.rot,idx,ov.dataset.zoom,ov.dataset.px,ov.dataset.py,body.clientWidth,body.clientHeight].join('|');
        if(!ov._dirty && ov._sig===sig) return;
        ov._sig=sig; ov._dirty=false;
        setText(ov.querySelector('.uvj-ori'), C.rot?'girada 90°':'normal');
        var th='', maxT=Math.min(C.hojas,24);
        for(var i=0;i<maxT;i++){
            var rows=rowsEnHoja(C,i), part=rows<C.filas;
            th+='<button type="button" class="uvj-tab'+(i===idx?' on':'')+(part?' part':'')+'" data-i="'+i+'">Hoja '+(i+1)+'<span class="uvj-tab-n">'+(rows*C.cols)+'</span></button>';
        }
        if(C.hojas>maxT) th+='<span class="uvj-tab on">… '+C.hojas+'</span>';
        if(tabs.innerHTML!==th) tabs.innerHTML=th;
        var zoom=parseFloat(ov.dataset.zoom)||1;
        var pxPerMM=body.clientWidth/((C.w*1000+2*PAD)/zoom);
        var nums=(Math.min(C.cw,C.ch)*pxPerMM)>24;
        if(!C.ok){
            body.innerHTML='<div class="uvj-ov-empty">La etiqueta no cabe en una hoja de '+C.w.toFixed(2)+' × '+C.largo.toFixed(2)+' m.<br>Reduce medidas o revisa el margen de mesa.</div>';
        } else {
            body.innerHTML=sheetSVG(C,idx,zoom,parseFloat(ov.dataset.px)||0,parseFloat(ov.dataset.py)||0,nums);
        }
        setText(ov.querySelector('.uvj-zoom span'), zoom.toFixed(1)+'x');
    }

    function cleanup(sel,L){
        var td=sel.closest('td')||sel.parentElement;
        var s=td.querySelector('.uvj-strip'); if(s) s.remove();
        var ch=sel.parentElement.querySelector('.uvj-chip'); if(ch) ch.remove();
        if(L){
            var ov=L.p.querySelector('.uvj-ov'); if(ov) ov.remove();
            L.p.querySelectorAll('[data-uvj-card]').forEach(function(c){ c.remove(); });
            restoreDist(L.p);
            if(L.util && L.util.dataset.uvjLocked==='1'){
                L.util.readOnly=false; L.util.classList.remove('uvj-locked');
                delete L.util.dataset.uvjLocked; L.util.title='';
            }
        }
    }

    function render(sel){
        var m=meta(sel);
        var L=inputs(sel);
        if(!isHoja(m)){ cleanup(sel,L); return; }
        if(!L) return;
        var C=compute(L,m);
        if(L.util){
            L.util.dataset.uvjLocked='1'; L.util.readOnly=true; L.util.classList.add('uvj-locked');
            L.util.title='Ancho útil de la hoja UVJ (fijo): '+C.w.toFixed(2)+' m';
            if(num(L.util.value)!==C.w) L.util.value=String(C.w);
        }
        if(!sel.parentElement.querySelector('.uvj-chip')){
            var chip=document.createElement('span'); chip.className='uvj-chip'; chip.textContent='UVJ';
            sel.parentElement.appendChild(chip);
        }
        strip(sel,C);
        var labels=statLabels(L.p);
        var mc=C.pct>15?'#dc2626':(C.pct>8?'#d97706':'#10b981');
        setStat(labels.prod,String(C.nEtiq), C.filasTot+' filas × '+C.cols+' cols · '+C.hojas+' hoja'+(C.hojas===1?'':'s')+(C.filasLibres>0?' · última: '+C.filasUlt+' fila'+(C.filasUlt===1?'':'s'):''), '#1c1c1e');
        setStat(labels.area,C.areaFact.toFixed(1)+' m²', C.uni==='unidades'?('pedido: '+C.cant+' u.'):('solicitado: '+C.cant.toFixed(1)+' m²'), '#2563eb');
        setStat(labels.mat,C.material.toFixed(2)+' m²', C.hojas+' × '+C.a.toFixed(2)+' m² por hoja', '#7c3aed');
        setStat(labels.costo,'$'+C.costo.toFixed(2), C.areaFact.toFixed(2)+' m² × $'+(num(valOr(L.precio, (L.ed||{}).precio))||10).toFixed(2), '#db2777');
        setStat(labels.merma,C.pct.toFixed(1)+'%', C.merma.toFixed(2)+' m²'+(C.filasLibres>0?' · '+C.filasLibres+' filas libres':' dentro de las hojas'), mc);
        extraCards(L.p,labels,C);
        overrideDist(L.p,C);
        var ov=overlay(L);
        if(ov){ ov._C=C; ov._dirty=true; paint(ov); }
    }

    function patchAll(){
        document.querySelectorAll('select[name="productos_ids[]"], select[name^="producto_"]').forEach(function(s){ render(s); });
    }

    function ownerSelect(target){
        var tr=target.closest('tr'); if(!tr) return null;
        var s=tr.querySelector('select[name="productos_ids[]"], select[name^="producto_"]');
        if(s) return s;
        var n=tr.previousElementSibling;
        while(n){
            s=n.querySelector('select[name="productos_ids[]"], select[name^="producto_"]');
            if(s) return s;
            n=n.previousElementSibling;
        }
        return null;
    }

    var REL='input[name="ancho_etiqueta[]"],input[name^="ancho_etiqueta_edit_"],input[name*="ancho_etiqueta"],input[name="alto_etiqueta[]"],input[name^="alto_etiqueta_edit_"],input[name*="alto_etiqueta"],input[name="precio_etiqueta[]"],input[name^="precio_etiqueta_edit_"],input[name*="precio_etiqueta"],input[name="mesa_etiqueta[]"],input[name^="mesa_etiqueta_edit_"],input[name*="mesa_etiqueta"],input[name="girar_etiqueta[]"],input[name^="girar_etiqueta_edit_"],input[name*="girar_etiqueta"],input[name="auto_girar_etiqueta[]"],input[name^="auto_girar_etiqueta_edit_"],input[name*="auto_girar_etiqueta"],input[name="cantidades[]"],input[name^="cantidad_"],input[name*="cantidad"],select[name="unidades[]"],select[name^="unidad_"],select[name*="unidad"],select[name="productos_ids[]"],select[name^="producto_"]';
    var t=null;
    function schedule(sel){
        if(t) clearTimeout(t);
        t=setTimeout(function(){ t=null; if(sel) render(sel); else patchAll(); },60);
    }

    document.addEventListener('input',function(e){
        if(e.target.matches && e.target.matches(REL)) schedule(ownerSelect(e.target));
    },true);
    document.addEventListener('change',function(e){
        // Si el usuario cambia el material de una línea ya guardada, se recuerda su
        // elección: si no, restoreEdit() volvía a poner el material original en cuanto
        // el DOM cambiaba y no se podía cambiar el material en "editar orden".
        // (El desplegable personalizado cs-select lanza el change por código, así que no
        // sirve e.isTrusted: se ignoran solo los change que lanza el propio restoreEdit.)
        if(!RESTAURANDO && e.target.matches && e.target.matches('select[name^="producto_"]')){
            var ed=editData(e.target);
            if(ed) ed.pid = e.target.value ? e.target.value : null;
        }
        if(e.target.matches && e.target.matches(REL)) schedule(ownerSelect(e.target));
    },true);

    var moT=null;
    new MutationObserver(function(muts){
        var rel=false;
        for(var i=0;i<muts.length;i++){
            var r=muts[i];
            if(r.type==='childList' && (r.addedNodes.length||r.removedNodes.length)){ rel=true; break; }
        }
        if(!rel) return;
        if(moT) clearTimeout(moT);
        moT=setTimeout(function(){ moT=null; restoreEdit(); patchAll(); },120);
    }).observe(document.body,{childList:true,subtree:true});

    var poT=null;
    new MutationObserver(function(){
        if(poT) clearTimeout(poT);
        poT=setTimeout(function(){ poT=null; patchAll(); },80);
    }).observe(document.body,{characterData:true,subtree:true});

    function start(){ restoreEdit(); patchAll(); }
    if(document.readyState==='loading') document.addEventListener('DOMContentLoaded',start);
    else start();

    window.addEventListener('load', function(){
        setTimeout(function(){ restoreEdit(); patchAll(); }, 1200);
        setTimeout(function(){ restoreEdit(); patchAll(); }, 2200);
    });

    window.addEventListener('resize',function(){
        document.querySelectorAll('.uvj-ov').forEach(function(ov){ ov._dirty=true; paint(ov); });
    });
})();
