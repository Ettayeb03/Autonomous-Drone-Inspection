const h=React.createElement, names={gas_leakage:"Fuite de gaz",crack:"Fissure",abscission:"Décollement",leakage:"Infiltration",corrosion:"Corrosion",bulge:"Gonflement"};
const api = '/api/captures';
const {useState, useEffect} = React;

function Gallery() {
 const [data, set] = useState({items: [], total: 0});
 const [page, go] = useState(0);
 const [status, info] = useState('Connexion…');
 const [busy, lock] = useState(null);
 const [notice, notify] = useState('');

 useEffect(() => {
   if (busy !== null) return;
   let active = true, timer;
   async function refresh() {
     try {
       const res = await fetch(api + '?offset=' + page * 12);
       if (!res.ok) throw Error();
       const next = await res.json();
       if (!active) return;
       if (page && !next.items.length) go(Math.max(0, Math.ceil(next.total / 12) - 1));
       set(next);
       info('Connecté');
     } catch {
       if (active) info('Hors ligne');
     }
     if (active) timer = setTimeout(refresh, 2500);
   }
   refresh();
   return () => { active = false; clearTimeout(timer) };
 }, [page, busy]);

 async function remove(id, stamp) {
   if (!confirm('Supprimer la capture n°' + id + ' de SQLite avec ses deux images et ses détections ? Les exports JPEG et CSV resteront sur disque.')) return;
   lock(id);
   try {
     const res = await fetch(api + '/' + id, {method:'DELETE', headers:{'X-Capture-Stamp':stamp}});
     if (!res.ok) throw Error();
     notify('Capture n°' + id + ' supprimée.');
   } catch {
     notify('Suppression impossible. Vérifiez la galerie et réessayez.');
   } finally {
     lock(null);
   }
 }
 return h('main',null,
 h('header',null,h('strong',null,'✥  DRONE INSPECTION'),h('span',null,status)),
 h('h1',null,'Captures confirmées ',h('small',null,data.total)),
 h('p',null,'Les défauts visibles pendant 3 secondes dans la fenêtre du drone sont archivés ici.'),
 notice && h('p',{role:'status',className:'notice'},notice),
 !data.total && h('aside',null,status==='Connecté'?'En attente de la première capture':status),
 h('section',null,...data.items.map(({id,stamp,defects,pose})=>
 h('article',{key:id+stamp},
 h('a',{href:'/annotated/'+id,target:'_blank'},h('img',{src:'/annotated/'+id,alt:'Agrandir la capture '+id})),
 h('div',null,h('time',null,new Date(stamp).toLocaleString('fr-FR')),
 ...defects.map((d,i)=>h('h3',{key:i,className:d.class_name==='gas_leakage'?'gas':''},names[d.class_name]||d.class_name,h('b',null,Math.round(d.confidence*100)+' %'))),
 h('p',null,'Drone · XYZ (m)  ',['x','y','z'].map(k=>pose[k]?.toFixed(1)??'—').join(' / ')),
 h('footer',null,h('a',{href:'/original/'+id,target:'_blank'},'Voir l’original ↗'),
 h('button',{className:'remove',disabled:busy!==null,onClick:()=>remove(id,stamp),'aria-label':'Supprimer la capture '+id},busy===id?'Suppression…':'Supprimer')))))),
 data.total>12 && h('footer',null,h('button',{disabled:!page,onClick:()=>go(page-1)},'Précédent'),page+1,h('button',{disabled:(page+1)*12>=data.total,onClick:()=>go(page+1)},'Suivant')))
}
ReactDOM.createRoot(document.getElementById('root')).render(h(Gallery));
