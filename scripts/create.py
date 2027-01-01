"""One entry point. Run with Python 3 outside Blender."""
import argparse, json, tempfile, subprocess, os, shutil, re, sys
from pathlib import Path
sys.dont_write_bytecode=True
import fabric
from smartphone import MODELS
from controls import CONTROLS, validate, describe
from faces import PROFILES
from face import BONES as FACE_BONES
from options import ITEMS,LEVELS,level,selected,GARMENTS,OUTFITS
ROOT=Path(__file__).resolve().parent
FACE_RIGS=('none','basic')
DEFAULT=dict(name='Mateo',sex='male',detail='auto',seed=42,cut='swept',
             face_shape='oval',finish='natural',
             beard=True,watch=True,cap=False,backpack=False,purse=False,bag=False,phone=False,jewelry=False,camera=False,skin='c48260',hair='251a19',eyes='6b492e',
             shirt='245051',tee='eddfc6',pants='966042',face_rig='none',glasses=False,glasses_color='2f3c4f',headphones=False,headphones_color='23252b',mask=False,mask_color='dde6ee',scarf=False,scarf_color='8c2f39',vest=False,vest_color='d4ec1c',
             backpack_color='243c54',purse_color='762f38',bag_color='508276',cap_color='243c54',cap_badge=True,bag_badge=True,triangles=[80000])
DEFAULT.update({k:v[0] for k,v in GARMENTS.items()})
DEFAULT.update({k:v.default for k,v in CONTROLS.items()})
PRESETS={'ana':dict(name='Ana',sex='female',seed=21,height=167,build=.98,face=.98,jaw=.95,nose=.94,
              cut='ponytail',beard=False,watch=False,shirt='934052',pants='354454',hair='39241d'),
         'sofia':dict(name='Sofia',face_shape='diamond',sex='female',seed=51,height=172,face=.96,cut='short',beard=False,
              skin='995b3f',hair='201b1a',shirt='536545',pants='3c3433'),
         'mateo':{},'leo':dict(name='Leo',face_shape='long',seed=63,height=173,build=.94,face=.96,jaw=.92,nose=.89,cut='short',
             beard=False,watch=False,skin='995b3f',hair='201b1a',shirt='833e32',pants='364357'),
         'tomas':dict(name='Tomas',face_shape='square',seed=170,height=187,build=1.06,face=1.02,jaw=1.0,nose=1.14,skin='d69b74',
             hair='583b2b',shirt='364960',pants='545642',eyes='527151')}
PRESETS.update({
 'ines': dict(name='Ines',sex='female',seed=75,face_shape='round',height=162,cut='short',
              beard=False,watch=False,hair='211715',skin='b97550',shirt='37677a',nose=.92),
 'elena': dict(name='Elena',sex='female',seed=92,face_shape='square',height=174,cut='ponytail',
               beard=False,hair='663c26',skin='df9e79',shirt='404660',jaw=.98,eye_spacing=1.035),
 'vera': dict(name='Vera',sex='female',seed=110,face_shape='heart',height=168,cut='swept',
              beard=False,watch=False,hair='362524',skin='905134',shirt='ac6b30',eyes='4e3425'),
 'clara': dict(name='Clara',sex='female',seed=222,face_shape='long',height=171,cut='ponytail',
               beard=False,hair='865030',skin='e5ae87',shirt='576950',eyes='566556',mouth=1.07),
 'bruno': dict(name='Bruno',seed=316,face_shape='round',height=176,build=1.06,cut='short',
               beard=False,skin='b07452',shirt='7c453d',hair='37211a'),
 'dario': dict(name='Dario',seed=183,face_shape='diamond',height=182,cut='short',
               beard=False,skin='895438',shirt='344b61',nose=1.12,eye_spacing=.975),
 'nico': dict(name='Nico',seed=298,face_shape='heart',height=175,cut='swept',
              beard=False,watch=False,skin='dda07b',hair='503021',shirt='596043',jaw=1.04),
})

def recipe(args):
 c={**DEFAULT,**PRESETS[args.preset]}
 if args.base:
  new=json.loads(Path(args.base).read_text())
  if not isinstance(new,dict) or set(new)-set(DEFAULT)-{'makehuman','smile','skin_age','assets','nedo','phone_hand','smartphone','case_color','phone_action','camera_action'}:raise ValueError('Usar una receta .json creada por este generador')
  c.update(new)
 if args.sex and args.sex!=c['sex']:
  if args.sex=='female':
   if not args.base and args.preset=='mateo':c.update(PRESETS['ana'])
   c['beard']=False
  elif args.beard is None:c['beard']=False
 if args.accessories is not None:
  if 'none' in args.accessories and len(args.accessories)>1:raise ValueError('Usar none sin otros accesorios')
  c.update({key:key in args.accessories for key in ITEMS})
 if getattr(args,'outfit',None):
  c.update(OUTFITS[args.outfit])
 elif getattr(args,'top',None) and not args.base:
  c['outer']='none'
 for key in DEFAULT:
  if getattr(args,key,None) is not None:c[key]=getattr(args,key)
 for key in ('makehuman','smile','skin_age'):
  if getattr(args,key,None) is not None:c[key]=getattr(args,key)
 if type(c.get('makehuman',False))!=bool or type(c.get('smile',0)) not in (int,float) or not 0<=c.get('smile',0)<=1:
  raise ValueError('Revisa --makehuman y --smile (0 a 1)')
 if 'skin_age' in c and (not c.get('makehuman') or type(c['skin_age'])!=int or not 18<=c['skin_age']<=85):
  raise ValueError('--skin-age requiere --makehuman y una edad adulta entre 18 y 85')
 if (c['cut']=='waves' or c.get('smile')) and not c.get('makehuman'):
  raise ValueError('waves y --smile requieren --makehuman')
 if c['cut']=='waves' and c['cap']:raise ValueError('Usa waves sin gorra')
 if not re.fullmatch(r'[\w-]{1,48}',c['name']):raise ValueError('Nombre de 1 a 48 letras, números, _ o -')
 for key in ('skin','hair','eyes','shirt','tee','pants','glasses_color','headphones_color','mask_color','scarf_color','vest_color','backpack_color','purse_color','bag_color','cap_color'):
  c[key]=c[key].lstrip('#').lower()
  if not re.fullmatch('[a-f0-9]{6}',c[key]):raise ValueError(key+' requiere 6 dígitos hexadecimales')
 for key,choices in GARMENTS.items():
  if c[key] not in choices:raise ValueError(key+' debe ser uno de '+', '.join(choices))
 if getattr(args,'assets',None) or 'assets' in c:
  from assets import configure
  configure(c,getattr(args,'assets',None),args.base)
 action=getattr(args,'phone_action',None)
 side=getattr(args,'phone_hand',None)
 if side or action or getattr(args,'smartphone',None) or getattr(args,'case_color',None):
  if args.phone is False:raise ValueError('No combinar --no-phone con un modelo, acción o color de teléfono')
  c['phone']=True
 if c['phone']:
  side=side or c.get('phone_hand','left')
  if side not in ('left','right'):raise ValueError('Mano de teléfono no válida')
  if side=='right' and (c['bag'] or c['camera'] and (getattr(args,'camera_action',None) or c.get('camera_action','shoot'))=='shoot'):
   raise ValueError('La bolsa o el disparador ocupan la derecha. Usa --phone-hand left.')
  if side=='right':c['phone_hand']=side
  else:c.pop('phone_hand',None)
  c['smartphone']=getattr(args,'smartphone',None) or c.get('smartphone','standard')
  if c['smartphone'] not in MODELS:raise ValueError('Modelo de teléfono no válido')
  if action or 'phone_action' in c or getattr(args,'demo',False):
   mode=action or c.get('phone_action','read' if c['bag'] else 'browse')
   if mode not in ('read','browse','hold'):raise ValueError('Acción de teléfono no válida')
   c['phone_action']=mode
  if getattr(args,'case_color',None):c['case_color']=args.case_color
  if 'case_color' in c:
   if not isinstance(c['case_color'],str) or not re.fullmatch('#?[a-fA-F0-9]{6}',c['case_color']):raise ValueError('Usa RRGGBB para --case-color')
   c['case_color']=c['case_color'].lstrip('#').lower()
 else:
  c.pop('phone_hand',None)
  c.pop('smartphone',None)
  c.pop('case_color',None)
  c.pop('phone_action',None)
 # La cámara colgada trae el gesto de fotografiar (clip Tomar_foto) salvo --camera-action none.
 if c['camera']:
  c['camera_action']=getattr(args,'camera_action',None) or c.get('camera_action','shoot')
  if c['camera_action'] not in ('shoot','none'):raise ValueError('Acción de cámara no válida')
 elif getattr(args,'camera_action',None)=='shoot':raise ValueError('--camera-action shoot requiere --camera')
 else:c.pop('camera_action',None)
 fabric.configure(c,args)
 validate(c)
 if type(c['seed'])!=int or not 0<=c['seed']<=2**32-1:raise ValueError('Semilla fuera de rango')
 if c['face_shape'] not in PROFILES:raise ValueError('Usar una forma de rostro válida: '+', '.join(PROFILES))
 if c['finish'] not in ('classic','natural'):raise ValueError('Acabado inválido')
 if c['face_rig'] not in FACE_RIGS:raise ValueError('face_rig debe ser uno de '+', '.join(FACE_RIGS))
 if c['sex'] not in ('female','male') or c['detail'] not in LEVELS:raise ValueError('Revisar sex o detail')
 if type(c['seed'])!=int or c['cut'] not in ['swept','short','bald','ponytail','bob','waves'] or any(type(c[k])!=bool for k in ('beard',*ITEMS)):raise ValueError('Revisar seed, cut, beard y accesorios')
 import npc
 least=npc.MIN_TRIANGLES if getattr(args,'npc',False) else npc.REGULAR_MIN
 if not isinstance(c['triangles'],list) or not c['triangles'] or any(type(n)!=int or n<least for n in c['triangles']):
  raise ValueError(f'Usar uno o varios máximos enteros desde {least}. '+('Con --npc se admite desde 4000.' if least>npc.MIN_TRIANGLES else 'Para menos, retopologizar y verificar aparte.'))
 c['triangles']=sorted(set(c['triangles']),reverse=True)
 return c
def main():
 ap=argparse.ArgumentParser(description='Humanos 3D con rig FK y presupuesto por LOD.')
 ap.add_argument('--list-controls',action='store_true',help='Mostrar los controles anatómicos y sus límites')
 ap.add_argument('--list-outfits',action='store_true',help='Mostrar conjuntos y cortes')
 ap.add_argument('--outfit',choices=OUTFITS,help='Aplicar el conjunto antes de las prendas y colores individuales')
 ap.add_argument('--camera-action',choices=('shoot','none'),help='Con --camera: incluir (shoot, por defecto) o no el clip Tomar_foto')
 ap.add_argument('--phone-action',choices=('read','browse','hold'),help='Leer, deslizar y tocar con el pulgar o solo sostener el teléfono')
 ap.add_argument('--phone-hand',choices=('left','right'),help='Mano que sostiene el teléfono (left por defecto)')
 ap.add_argument('--smartphone',choices=MODELS,help='Modelo de teléfono')
 ap.add_argument('--case-color',help='Color de la funda RRGGBB')
 ap.add_argument('--nedo',choices=('off',*fabric.SLOTS),help='Simular la caída en reposo antes de crear los niveles de detalle')
 ap.add_argument('--nedo-root',type=Path,help='Repositorio local de NeDO de confianza. También admite NEDO_ROOT')
 ap.add_argument('--fabric',choices=fabric.MATERIALS,help='Material de la prenda simulada')
 ap.add_argument('--settle',type=int,help='Fotogramas de asentamiento NeDO (2–120)')
 ap.add_argument('--assets',type=Path,help='Lista JSON de prendas y accesorios externos')
 ap.add_argument('--out',type=Path)
 src=ap.add_mutually_exclusive_group()
 src.add_argument('--base');src.add_argument('--preset',choices=PRESETS,default='mateo')
 ap.add_argument('--accessories',nargs='+',choices=(*ITEMS,'none'),help='Reemplazar la selección completa. Usar --cap o --no-cap para cambios individuales.')
 for key,value in DEFAULT.items():
  if type(value)==bool:ap.add_argument('--'+key,action=argparse.BooleanOptionalAction,default=None)
  elif key in GARMENTS:ap.add_argument('--'+key,choices=GARMENTS[key])
  elif key=='face_rig':ap.add_argument('--face-rig',choices=FACE_RIGS,help='Rig facial: none (53 huesos) o basic (mandíbula, ojos y 31 morfos)')
  elif key=='face_shape':ap.add_argument('--face-shape',choices=PROFILES)
  elif key in CONTROLS:
   spec=CONTROLS[key]
   ap.add_argument('--'+key.replace('_','-'),type=type(value),help=f'{spec.label} ({spec.low}–{spec.high})')
  elif key=='sex':ap.add_argument('--sex',choices=['male','female'])
  elif key=='finish':ap.add_argument('--finish',choices=['natural','classic'])
  elif key=='detail':ap.add_argument('--detail',choices=LEVELS)
  elif key in ('glasses_color','headphones_color','mask_color','scarf_color','vest_color','backpack_color','purse_color','bag_color','cap_color'):ap.add_argument('--'+key.replace('_','-'),help=dict(glasses_color='Color de la montura',headphones_color='Color de los audífonos',mask_color='Color de la mascarilla',scarf_color='Color de la bufanda',vest_color='Color de la tela del chaleco reflectante',backpack_color='Color de la mochila',purse_color='Color de la cartera',bag_color='Color del bolso de mano',cap_color='Color de la gorra')[key]+' RRGGBB')
  elif key=='triangles':ap.add_argument('--triangles',type=int,nargs='+')
  else:ap.add_argument('--'+key,type=type(value))
 ap.add_argument('--calibrate-views',type=Path,nargs='+',help='JSON de control frontal y oblicuos en el mismo orden')
 ap.add_argument('--fit-views',type=Path,nargs='+',help='Una o dos referencias oblicuas con --fit-face')
 ap.add_argument('--makehuman',action=argparse.BooleanOptionalAction,default=None,help='Acabado MakeHuman para NPC SMS2 de 8000 o 14000 triángulos')
 ap.add_argument('--skin-age',type=int,help='Marcas de expresión de la piel adulta MakeHuman (18 a 85)')
 ap.add_argument('--smile',type=float,help='Sonrisa en reposo del retrato MakeHuman (0 a 1)')
 ap.add_argument('--fit-face',type=Path,help='Ajustar proporciones desde el JSON de detect_face.py')
 ap.add_argument('--photo-pbr',type=float,help='Intensidad de relieve y rugosidad de la foto (0–1, por defecto 0.8)')
 ap.add_argument('--skin-photo',type=Path,help='JSON local con fotografía frontal y puntos de la cara')
 ap.add_argument('--portrait',action='store_true',help='Añadir retratos frontal y tres cuartos de cada nivel')
 ap.add_argument('--demo',action='store_true',help='Incluir el clip de diagnóstico en los archivos finales')
 ap.add_argument('--skip-previews',action='store_true',help='Omitir PNG de estudio y NPC en lotes (conserva los GLB y .blend)')
 ap.add_argument('--samples',type=int,default=8)
 ap.add_argument('--npc',action='store_true',help='Añadir por nivel un GLB para juego con un solo material horneado desde 100.000 triángulos (admite desde 4000)')
 ap.add_argument('--npc-texture',type=int,default=1024,help='Lado de las texturas del NPC: 512, 1024 o 2048')
 ap.add_argument('--rig',choices=('generador','sms2'),default='generador',help='Esqueleto del NPC: el del generador o el de los pasajeros de SMS2 (nombres, ejes y mallas piel, ropa, zapatos y pelo)')
 ap.add_argument('--avatar-kit',action='store_true',help='Kit de avatar: un morfo por control (máximo y mínimo) y el desplazamiento de los huesos, para ajustar el personaje en el juego (requiere --npc --rig sms2)')
 ap.add_argument('--poses',type=Path,help='Archivo JSON de clips de manos que se hornean en el GLB como pose_<nombre>')
 ap.add_argument('--pose-presets',type=Path,nargs='+',default=[],help='Presets de mano propios; pisan a los del generador con el mismo nombre')
 ap.add_argument('--strict',action='store_true',help='Fallar si una pose pide algo fuera de la anatomía en vez de recortarlo')
 ap.add_argument('--list-poses',action='store_true',help='Mostrar los presets de mano')
 args=ap.parse_args()
 if args.list_controls:return describe()
 if args.list_poses:
  import hand
  for name,pose in hand.load_presets(*args.pose_presets).items():print(f'{name:<12}',json.dumps(pose,ensure_ascii=False))
  return
 if args.list_outfits:
  print('Conjunto     Superior      Inferior      Exterior     --tee   --pants --shirt')
  for name,c in OUTFITS.items():
   print(f"{name:<12} {c['top']:<13} {c['bottom']:<13} {c['outer']:<12} {c['tee']}  {c['pants']}  {c['shirt']}")
  return
 if args.out is None:ap.error('Falta --out')
 try:
  c=recipe(args)
  fit_report=None
  if args.calibrate_views and not args.fit_views:raise ValueError('--calibrate-views requiere --fit-views')
  if args.fit_views and not args.fit_face:raise ValueError('--fit-views requiere --fit-face')
  if args.fit_face:
   from fit_face import fit
   locked={key for key in CONTROLS if getattr(args,key,None) is not None}|({'face_shape'} if args.face_shape else set())
   front=json.loads(args.fit_face.read_text(encoding='utf8'))
   if isinstance(front,dict) and front.get('yaw',0):raise ValueError('--fit-face requiere una vista frontal')
   if isinstance(front,dict) and 'scan' in front:
    if args.fit_views:raise ValueError('No mezcles --more con --fit-views')
    from face_scan import apply_scan
    c,fit_report=apply_scan(c,front,locked)
   else:
    c,fit_report=fit(c,front,locked)
   if args.fit_views:
    import multiview
    refs=[json.loads(path.read_text(encoding='utf8')) for path in args.fit_views]
    baseline=[json.loads(path.read_text(encoding='utf8')) for path in args.calibrate_views] if args.calibrate_views else None
    c,fit_report['depth']=multiview.fit(c,front,refs,locked,baseline)
   validate(c)
  source=None
  if args.photo_pbr is not None and not args.skin_photo:
   raise ValueError('--photo-pbr requiere --skin-photo')
  pbr=.8 if args.photo_pbr is None else args.photo_pbr
  if not 0<=pbr<=1:raise ValueError('--photo-pbr debe estar entre 0 y 1')
  if args.skin_photo:
   if c['finish']!='natural':raise ValueError('--skin-photo requiere --finish natural')
   import photo_skin
   source=photo_skin.read(args.skin_photo)
  clips={}
  if args.poses:
   import hand
   clips=hand.clips(json.loads(args.poses.read_text()),c['joint_laxity'],hand.load_presets(*args.pose_presets),args.strict)
   if c['phone'] and any(key[c.get('phone_hand','left')] is not None for clip in clips.values() for key in clip['keys']):
    occupied='derecha' if c.get('phone_hand')=='right' else 'izquierda'
    raise ValueError(f'El teléfono ocupa la mano {occupied}. Deja esa mano en rest o usa --no-phone.')
 except (OSError,ValueError) as e:ap.error(str(e))
 import npc
 if args.npc_texture not in npc.TEXTURES:ap.error('--npc-texture admite 512, 1024 o 2048')
 if args.rig!='generador' and not args.npc:ap.error('--rig requiere --npc')
 rig=None if args.rig=='generador' else args.rig
 # Only the SMS2 NPC prototype uses fixed eye panels, never a morphable avatar.
 if rig!='sms2' or args.avatar_kit or not set(c['triangles']) <= {8000,14000} or c['finish']!='natural':
  os.environ.pop('SMS2_CLOSE_PREVIEW',None)
  if c.get('makehuman'):ap.error('--makehuman requiere --npc --rig sms2 --finish natural --triangles 14000 u 8000 sin --avatar-kit')
 elif c.get('makehuman'):
  import mh_finish
  if not mh_finish.installed():ap.error('Faltan muestras de MakeHuman. Ejecuta python3 -B scripts/setup_makehuman.py --download')
  os.environ['SMS2_CLOSE_PREVIEW']='1'
 if rig and c['face_rig']!='none':ap.error('--rig sms2 usa los 53 huesos del cuerpo: quitar --face-rig basic')
 if args.avatar_kit and rig!='sms2':ap.error('--avatar-kit requiere --npc --rig sms2')
 if c.get('phone_action') in ('read','browse'):args.demo=True
 blender=shutil.which('blender')
 if not blender:raise SystemExit('Requiere Blender 4.3 en PATH')
 import geometry,joints
 from verify import verify
 out=args.out.resolve();out.mkdir(exist_ok=True,parents=True)
 name=c['name']
 if any(out.glob(name+'-*')):raise SystemExit('Usar otro directorio o nombre para conservar la versión anterior.')
 with tempfile.TemporaryDirectory(dir=out) as tmp:
  tmp=Path(tmp)
  from assets import stage,portable
  try:
   addon=fabric.addon_root(args.nedo_root) if 'nedo' in c else None
   stage(c.get('assets',[]),tmp)
  except (OSError,ValueError) as exc:ap.error(str(exc))
  (tmp/(name+'-receta.json')).write_text(json.dumps(portable(c,out),indent=2))
  if clips:(tmp/'poses.json').write_text(json.dumps(clips))
  results=[]
  kits={}
  def build_level(stem,cap,demo,portrait,game=False):
   kit=args.avatar_kit and game
   if kit:
    import avatar_kit
    print(stem,'kit de avatar: morfos de',len(avatar_kit.controls()),'controles',flush=True)
    kits[stem]=avatar_kit.compute(c,cap)
    avatar_kit.save(kits[stem],tmp/'kit.npz')
   try:geometry.build(c,cap,tmp/'data.gz',source,pbr)
   except ValueError as exc:ap.error(str(exc))
   cmd=[blender,'-b','--factory-startup','--disable-autoexec','-t','6','--python-exit-code','1','-P',str(ROOT/'export.py'),'--',stem,str(cap),str(int(demo)),str(max(2,args.samples)),str(int(portrait))]
   if addon:cmd.append(addon)
   logfile=tmp/'build.log'
   with logfile.open('w') as log:
    result=subprocess.run(cmd,cwd=tmp,stdout=log,stderr=subprocess.STDOUT,env={**os.environ,'NPC':'1' if game else '0','KIT':'1' if kit else '0','SKIP_PREVIEWS':str(int(args.skip_previews))})
   if result.returncode:raise SystemExit(logfile.read_text(errors='replace')[-3500:]+'\nFalló Blender')
  if args.npc:
   # The bake reads folds, seams and the face from a dense build of the same recipe.
   origin=npc.source_cap(c['triangles'], avatar_kit=args.avatar_kit)
   source_blend=tmp/(name+'-'+str(origin)+'.blend') if origin else tmp/'_fuente-npc.blend'
   if not origin:build_level('_fuente-npc',npc.SOURCE,False,False)
  for cap in c['triangles']:
   stem=name+'-'+str(cap)
   # The dense source level keeps every piece: it is what the NPC bake reads.
   build_level(stem,cap,args.demo,args.portrait,args.npc and cap!=origin)
   skeleton=json.loads((tmp/'skeleton.json').read_text())
   limits=joints.embed(skeleton,tmp/(stem+'.glb'),c['joint_laxity'])
   kit_names=[m for k in kits.get(stem,{}).get('controls',{}).values() for m in k['morphs']]
   report=verify(tmp/(stem+'.glb'),cap,args.demo,selected(c),level(c,cap),clips=list(clips),phone_action=c.get('phone_action'),kit=kit_names,camera_action=c.get('camera_action'))
   if c.get('assets'):
    fit=json.loads((tmp/'fit.json').read_text())
    if set(fit)!=set(report['external']):raise ValueError('Faltan recursos externos en GLB')
    for slot,value in fit.items():
     report['external'][slot].update(value)
   report['joint_limits']=limits
   report['hands']=json.loads((tmp/'hands.json').read_text())
   report['hands']['warnings']=[w for clip in clips.values() for k in clip['keys'] for w in k.get('warnings',[])]
   report['clothes']={k:c[k] for k in GARMENTS}
   if c['phone']:report['smartphone']=dict(model=c['smartphone'],case_color=c.get('case_color',MODELS[c['smartphone']][1]))
   if c.get('camera_action')=='shoot':
    from camera_motion import check_export as camera_check
    report['camera']=json.loads((tmp/'camera.json').read_text())
    report['camera']['clips']=camera_check(tmp/(stem+'.glb'),report['camera'])
   if c.get('phone_action') in ('read','browse'):
    report['smartphone'].update(json.loads((tmp/'mobile.json').read_text()))
    from mobile_motion import check_export
    report['clips']=check_export(tmp/(stem+'.glb'),report['smartphone'])
   if addon:report['nedo']=json.loads((tmp/'drape.json').read_text())
   if c.get('makehuman'):report['makehuman']=True
   if fit_report:report['face_fit']=fit_report
   if source:
    report['skin_photo']=True
    report['photo_pbr']=pbr
   report['sex']=c['sex']
   report['face_shape']=c['face_shape']
   report['face']=dict(rig=c['face_rig'],bones=[b for b in FACE_BONES if b in report['hierarchy']],morphs=report['morphs'].get('01 Rostro · Piel',[]))
   if bool(report['face']['bones'])!=(c['face_rig']=='basic'):raise ValueError('El rig facial del GLB no coincide con la receta')
   if results and results[0]['hierarchy']!=report['hierarchy']:raise ValueError('Jerarquía inconsistente entre LOD')
   if results and results[0]['anatomy_cm']!=report['anatomy_cm']:raise ValueError('Cambió el reposo entre LOD')
   if results and results[0]['hands']['axes']!=report['hands']['axes']:raise ValueError('Cambiaron los ejes de la mano entre LOD')
   if results and results[0]['joint_limits']!=report['joint_limits']:raise ValueError('Cambiaron los límites articulares entre LOD')
   if args.npc:
    glb=tmp/(stem+'-npc.glb')
    info=npc.bake(blender,tmp/(stem+'.blend'),source_blend,glb,args.npc_texture,None if args.skip_previews else tmp/(stem+'-npc.png'),rig)
    npc.patch(glb,None if rig else limits)
    report['npc']={**npc.verify(glb,tmp/(stem+'.glb'),cap,report,rig),**info}
    if stem in kits:
     import avatar_kit
     report['avatar_kit']=avatar_kit.write_json(kits[stem],c,skeleton,npc.rig_preset(rig),tmp/(stem+'-kit.json'),json.loads((tmp/'kit-export.json').read_text()))
   results.append(report)
   print(stem,report['triangles'],'triángulos',len(report['hierarchy']),'huesos',flush=True)
   if args.npc:print(stem+'-npc',report['npc']['triangles'],'triángulos',len(report['npc']['materials']),'materiales',report['npc']['draw_calls'],'llamadas de dibujo',flush=True)
  (tmp/(name+'-control.json')).write_text(json.dumps(results,indent=2,ensure_ascii=False))
  for p in tmp.glob(name+'-*'):p.rename(out/p.name)
if __name__=='__main__':main()
