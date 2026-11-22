// Engine: E4 · Owner: Pranav K Chougule · Implements: FR28 (3D view of the live warehouse)
// Design decision: the 3D scene is a plain three.js class, not React components.
// Everything here changes every animation frame (robots gliding, forks rising), so we
// mutate meshes directly and let React own only the panels around it.
// Visual rules: light, realistic, uncluttered. Only four kinds of labels exist:
// rack numbers (R01-R12), the three areas (INBOX, OUTBOX, CHARGING STATION) and robots.
import * as THREE from 'three'
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js'
import { AREA_COLORS, STATE_COLORS, binClass, tint } from '../../lib/constants'
import type { Bin, Cell, GridInfo, Rack, Robot } from '../../lib/types'
import { tickFraction, useStore } from '../../store/useStore'

const LEVEL_H = 0.6
const BOX = { ok: new THREE.Color(0xc8a27a), low: new THREE.Color(0xf59e0b) }

interface RackObj { rack: Rack; g: THREE.Group; mats: THREE.MeshStandardMaterial[]; boxMat: THREE.MeshStandardMaterial
  boxes: THREE.InstancedMesh; outline: THREE.LineSegments; lift: number; liftTo: number; fade: number; fadeTo: number; label: HTMLDivElement; hit: THREE.Mesh }
interface RobotObj { g: THREE.Group; lamp: THREE.Mesh; fork: THREE.Mesh; tote: THREE.Mesh; line: THREE.Line; goal: THREE.Mesh; heading: number; label: HTMLDivElement }
interface AreaObj { name: string; center: THREE.Vector3; label: HTMLDivElement }

export interface TwinView { selRack: string | null; selRobot: string | null; xray: boolean; riding: string | null; heat: boolean; viewTick: number | null }
export interface TwinCallbacks { onRack: (id: string) => void; onRobot: (id: string) => void }

export class TwinScene {
  renderer: THREE.WebGLRenderer
  scene = new THREE.Scene()
  camera = new THREE.PerspectiveCamera(42, 1, 0.1, 300)
  controls: OrbitControls
  grid: GridInfo | null = null
  racks = new Map<string, RackObj>()
  robots = new Map<string, RobotObj>()
  areas: AreaObj[] = []
  view: TwinView = { selRack: null, selRobot: null, xray: false, riding: null, heat: false, viewTick: null }
  private world = new THREE.Group()
  private heat = new THREE.Group()
  private tween: { p0: THREE.Vector3; t0: THREE.Vector3; p1: THREE.Vector3; t1: THREE.Vector3; start: number } | null = null
  private raf = 0
  private clock = new THREE.Clock()
  private ray = new THREE.Raycaster()
  private drawerPx = 0
  private home = { pos: new THREE.Vector3(0, 30, 30), target: new THREE.Vector3(0, 0, 1) }
  private canvas: HTMLCanvasElement
  private labels: HTMLDivElement
  private cb: TwinCallbacks

  constructor(canvas: HTMLCanvasElement, labels: HTMLDivElement, cb: TwinCallbacks) {
    this.canvas = canvas
    this.labels = labels
    this.cb = cb
    this.renderer = new THREE.WebGLRenderer({ canvas, antialias: true })
    this.renderer.setPixelRatio(Math.min(2, devicePixelRatio))
    this.renderer.setClearColor(0xeef1f5)
    this.renderer.shadowMap.enabled = true
    this.renderer.shadowMap.type = THREE.PCFSoftShadowMap
    this.controls = new OrbitControls(this.camera, canvas)
    this.controls.enableDamping = true
    this.controls.maxPolarAngle = Math.PI * 0.46
    this.controls.minDistance = 5
    this.controls.maxDistance = 80
    this.scene.fog = new THREE.Fog(0xeef1f5, 60, 130)
    this.scene.add(new THREE.HemisphereLight(0xffffff, 0xd6dbe3, 1.6))
    const sun = new THREE.DirectionalLight(0xffffff, 1.6)
    sun.position.set(-12, 26, 14)
    sun.castShadow = true
    sun.shadow.mapSize.set(2048, 2048)
    Object.assign(sun.shadow.camera, { left: -22, right: 22, top: 22, bottom: -22, near: 1, far: 70 })
    this.scene.add(sun, this.world, this.heat)
    let down: [number, number] | null = null
    canvas.addEventListener('pointerdown', (e) => { down = [e.clientX, e.clientY] })
    canvas.addEventListener('pointerup', (e) => { if (down && Math.hypot(e.clientX - down[0], e.clientY - down[1]) < 5) this.pick(e); down = null })
    this.loop()
  }

  private X = (c: number) => c + 0.5 - (this.grid?.cols ?? 0) / 2
  private Z = (r: number) => r + 0.5 - (this.grid?.rows ?? 0) / 2

  setGrid(grid: GridInfo) {
    this.grid = grid
    this.world.clear()
    this.racks.forEach((o) => o.label.remove())
    this.robots.forEach((o) => { o.label.remove(); this.scene.remove(o.g, o.line, o.goal) })
    this.areas.forEach((a) => a.label.remove())
    this.racks.clear()
    this.robots.clear()
    this.areas = []
    const size = Math.max(grid.rows, grid.cols)
    // Framed so the whole floor (parking row included) sits left of the side panel.
    this.home = { pos: new THREE.Vector3(size * 0.12, size * 1.05, size * 0.95), target: new THREE.Vector3(size * 0.12, 0, size * 0.1) }
    this.camera.position.copy(this.home.pos)
    this.controls.target.copy(this.home.target)
    const floor = new THREE.Mesh(new THREE.PlaneGeometry(grid.cols + 2, grid.rows + 2), new THREE.MeshStandardMaterial({ color: 0xdfe3e8, roughness: 0.92 }))
    floor.rotation.x = -Math.PI / 2
    floor.position.y = -0.01
    floor.receiveShadow = true
    this.world.add(floor)
    this.addFloorEdge(grid)
    for (const [name, cells] of Object.entries(grid.areas ?? {})) if (cells.length) this.addArea(name, cells)
    for (const rack of grid.racks) this.addRack(rack)
  }

  /** A thin painted border around the working floor: the "building" without walls that hide anything. */
  private addFloorEdge(grid: GridInfo) {
    const w = grid.cols, h = grid.rows
    const pts = [[-w / 2, -h / 2], [w / 2, -h / 2], [w / 2, h / 2], [-w / 2, h / 2], [-w / 2, -h / 2]].map(([x, z]) => new THREE.Vector3(x, 0.01, z))
    this.world.add(new THREE.Line(new THREE.BufferGeometry().setFromPoints(pts), new THREE.LineBasicMaterial({ color: 0x94a3b8 })))
  }

  /** INBOX / OUTBOX / CHARGING STATION: a coloured floor zone with a border and one big label. */
  private addArea(name: string, cells: Cell[]) {
    const color = new THREE.Color(AREA_COLORS[name] ?? '#64748b')
    const rs = cells.map(([r]) => r), cs = cells.map(([, c]) => c)
    const r0 = Math.min(...rs), r1 = Math.max(...rs), c0 = Math.min(...cs), c1 = Math.max(...cs)
    const w = c1 - c0 + 1, d = r1 - r0 + 1
    const center = new THREE.Vector3(this.X((c0 + c1) / 2), 0, this.Z((r0 + r1) / 2))
    const pad = new THREE.Mesh(new THREE.PlaneGeometry(w, d), new THREE.MeshStandardMaterial({ color, transparent: true, opacity: 0.18, roughness: 1 }))
    pad.rotation.x = -Math.PI / 2
    pad.position.set(center.x, 0.004, center.z)
    pad.receiveShadow = true
    const edge = new THREE.LineSegments(new THREE.EdgesGeometry(new THREE.PlaneGeometry(w, d)), new THREE.LineBasicMaterial({ color }))
    edge.rotation.x = -Math.PI / 2
    edge.position.set(center.x, 0.008, center.z)
    this.world.add(pad, edge)
    if (name === 'CHARGING STATION') for (const [r, c] of cells) { // a small charger post behind each dock
      const post = new THREE.Mesh(new THREE.BoxGeometry(0.5, 0.9, 0.25), new THREE.MeshStandardMaterial({ color: 0x334155, roughness: 0.6 }))
      post.position.set(this.X(c), 0.45, this.Z(r) - 0.42)
      post.castShadow = true
      const light = new THREE.Mesh(new THREE.BoxGeometry(0.3, 0.08, 0.05), new THREE.MeshStandardMaterial({ color, emissive: color, emissiveIntensity: 0.6 }))
      light.position.set(this.X(c), 0.7, this.Z(r) - 0.29)
      this.world.add(post, light)
    }
    const label = document.createElement('div')
    label.className = 'lbl area'
    label.textContent = name
    label.style.setProperty('--c', AREA_COLORS[name] ?? '#64748b')
    label.onclick = () => this.flyTo(center, Math.max(w, d) + 6)
    this.labels.appendChild(label)
    this.areas.push({ name, center, label })
  }

  private addRack(rack: Rack) {
    const g = new THREE.Group()
    g.position.set(this.X(rack.c0 + (rack.length - 1) / 2), 0, this.Z(rack.row))
    const upright = new THREE.MeshStandardMaterial({ color: 0x1e3a8a, metalness: 0.4, roughness: 0.45, transparent: true })
    const beam = new THREE.MeshStandardMaterial({ color: 0xf97316, metalness: 0.3, roughness: 0.5, transparent: true })
    const deck = new THREE.MeshStandardMaterial({ color: 0xcbd5e1, roughness: 0.8, transparent: true })
    const L = rack.length, H = LEVEL_H * 4
    for (let i = 0; i <= L; i += Math.max(1, Math.ceil(L / 4))) for (const dz of [-0.42, 0.42]) { // uprights every few slots
      const up = new THREE.Mesh(new THREE.BoxGeometry(0.07, H + 0.1, 0.07), upright)
      up.position.set(i - L / 2, H / 2, dz)
      up.castShadow = true
      g.add(up)
    }
    for (const dz of [-0.42, 0.42]) {
      const end = new THREE.Mesh(new THREE.BoxGeometry(0.07, H + 0.1, 0.07), upright)
      end.position.set(L / 2, H / 2, dz)
      g.add(end)
    }
    for (let l = 0; l <= 4; l++) {
      const d = new THREE.Mesh(new THREE.BoxGeometry(L, 0.04, 0.88), deck)
      d.position.y = l * LEVEL_H + 0.02
      d.castShadow = d.receiveShadow = true
      g.add(d)
      if (l > 0) for (const dz of [-0.45, 0.45]) {
        const b = new THREE.Mesh(new THREE.BoxGeometry(L, 0.07, 0.04), beam)
        b.position.set(0, l * LEVEL_H - 0.02, dz)
        g.add(b)
      }
    }
    const boxMat = new THREE.MeshStandardMaterial({ roughness: 0.85, transparent: true })
    const boxes = new THREE.InstancedMesh(new THREE.BoxGeometry(0.78, 0.42, 0.66), boxMat, L * 4)
    boxes.castShadow = true
    g.add(boxes)
    const hit = new THREE.Mesh(new THREE.BoxGeometry(L, H, 1), new THREE.MeshBasicMaterial({ visible: false }))
    hit.position.y = H / 2
    hit.userData.rackId = rack.id
    g.add(hit)
    const outline = new THREE.LineSegments(new THREE.EdgesGeometry(new THREE.BoxGeometry(L + 0.15, H + 0.2, 1.05)), new THREE.LineBasicMaterial({ color: 0x2563eb }))
    outline.position.y = H / 2
    outline.visible = false
    g.add(outline)
    this.world.add(g)
    const label = document.createElement('div')
    label.className = 'lbl rack'
    label.textContent = rack.id
    label.onclick = () => this.cb.onRack(rack.id)
    this.labels.appendChild(label)
    this.racks.set(rack.id, { rack, g, mats: [upright, beam, deck], boxMat, boxes, outline, lift: 0, liftTo: 0, fade: 1, fadeTo: 1, label, hit })
  }

  /** One box per stocked slot: cardboard when OK, amber when low, the robot's colour when a robot is coming for it. */
  setBins(bins: Record<string, Bin>, targets: Record<string, Robot>) {
    const m = new THREE.Object3D()
    for (const o of this.racks.values()) {
      let i = 0, low = false
      for (let level = 1; level <= 4; level++) for (let slot = 1; slot <= o.rack.length; slot++) {
        const id = `${o.rack.id}-L${level}-S${String(slot).padStart(2, '0')}`
        const b = bins[id], cls = binClass(b)
        low ||= cls === 'low'
        const fill = cls === 'empty' ? 0.001 : 0.55 + 0.45 * Math.min(1, (b?.qty ?? 0) / 30) // fuller slots, taller boxes
        m.position.set(slot - 1 - (o.rack.length - 1) / 2, (level - 1) * LEVEL_H + 0.04 + 0.21 * fill, 0)
        m.scale.set(cls === 'empty' ? 0.001 : 1, fill, cls === 'empty' ? 0.001 : 1)
        m.updateMatrix()
        o.boxes.setMatrixAt(i, m.matrix)
        o.boxes.setColorAt(i, targets[id] ? new THREE.Color(tint(targets[id].id)) : cls === 'low' ? BOX.low : BOX.ok)
        i++
      }
      o.boxes.instanceMatrix.needsUpdate = true
      if (o.boxes.instanceColor) o.boxes.instanceColor.needsUpdate = true
      o.label.classList.toggle('low', low)
    }
  }

  syncRobots(robots: Record<string, Robot>) {
    for (const r of Object.values(robots)) if (!this.robots.has(r.id)) this.addRobot(r)
    for (const [id, o] of this.robots) if (!robots[id]) { this.scene.remove(o.g, o.line, o.goal); o.label.remove(); this.robots.delete(id) }
    const t = useStore.getState().t
    for (const r of Object.values(robots)) {
      const o = this.robots.get(r.id)!
      const pts = [new THREE.Vector3(this.X(r.cell[1]), 0.05, this.Z(r.cell[0])),
        ...r.path.filter(([tt]) => tt > t).map(([, a, b]) => new THREE.Vector3(this.X(b), 0.05, this.Z(a)))]
      o.line.geometry.dispose()
      o.line.geometry = new THREE.BufferGeometry().setFromPoints(pts)
      o.line.computeLineDistances()
      o.line.visible = pts.length > 1 && this.view.viewTick == null
      ;(o.line.material as THREE.LineDashedMaterial).opacity = this.view.selRobot && this.view.selRobot !== r.id ? 0.25 : 1
      const last = r.path[r.path.length - 1]
      o.goal.visible = pts.length > 1 && this.view.viewTick == null
      if (last) o.goal.position.set(this.X(last[2]), 0.06, this.Z(last[1]))
    }
  }

  private addRobot(r: Robot) {
    const g = new THREE.Group()
    const body = new THREE.Mesh(new THREE.BoxGeometry(0.72, 0.26, 0.72), new THREE.MeshStandardMaterial({ color: tint(r.id), roughness: 0.35, metalness: 0.15 }))
    body.position.y = 0.17
    body.castShadow = true
    const lamp = new THREE.Mesh(new THREE.BoxGeometry(0.46, 0.05, 0.46), new THREE.MeshStandardMaterial({ color: 0xffffff, emissive: 0xffffff, emissiveIntensity: 0.5 }))
    lamp.position.y = 0.32
    const mast = new THREE.Mesh(new THREE.BoxGeometry(0.08, 1, 0.08), new THREE.MeshStandardMaterial({ color: 0x475569 }))
    mast.position.set(0, 0.8, 0.32)
    mast.castShadow = true
    const fork = new THREE.Mesh(new THREE.BoxGeometry(0.6, 0.04, 0.5), new THREE.MeshStandardMaterial({ color: 0x94a3b8 }))
    fork.position.y = 0.4
    const tote = new THREE.Mesh(new THREE.BoxGeometry(0.6, 0.32, 0.5), new THREE.MeshStandardMaterial({ color: 0xc8a27a }))
    tote.visible = false
    g.add(body, lamp, mast, fork, tote)
    g.userData.robotId = r.id
    const line = new THREE.Line(new THREE.BufferGeometry(), new THREE.LineDashedMaterial({ color: tint(r.id), dashSize: 0.35, gapSize: 0.2, transparent: true, depthTest: false }))
    line.renderOrder = 5
    const goal = new THREE.Mesh(new THREE.RingGeometry(0.22, 0.34, 24), new THREE.MeshBasicMaterial({ color: tint(r.id), side: THREE.DoubleSide, depthTest: false }))
    goal.rotation.x = -Math.PI / 2
    goal.renderOrder = 6
    this.scene.add(g, line, goal)
    const label = document.createElement('div')
    label.className = 'lbl robot'
    label.style.setProperty('--c', tint(r.id))
    label.onclick = () => this.cb.onRobot(r.id)
    this.labels.appendChild(label)
    g.position.set(this.X(r.cell[1]), 0, this.Z(r.cell[0]))
    this.robots.set(r.id, { g, lamp, fork, tote, line, goal, heading: 0, label })
  }

  setView(v: Partial<TwinView>) {
    const prev = this.view
    this.view = { ...this.view, ...v }
    for (const o of this.racks.values()) {
      o.outline.visible = this.view.selRack === o.rack.id
      o.fadeTo = this.view.selRack && this.view.selRack !== o.rack.id ? 0.25 : 1
      o.liftTo = this.view.selRack === o.rack.id ? 0.25 : 0
    }
    if (v.selRack && v.selRack !== prev.selRack) this.flyToRack(v.selRack)
    else if (v.selRobot && v.selRobot !== prev.selRobot) this.flyToRobot(v.selRobot)
    if (v.riding !== undefined) this.controls.enabled = !v.riding
  }

  setHeat(bookings: [number, number, number, string][]) {
    this.heat.clear()
    if (!this.view.heat) return
    const geo = new THREE.PlaneGeometry(0.86, 0.86)
    const t = useStore.getState().t
    for (const [r, c, tt, who] of bookings) {
      if (tt < t || tt > t + 12) continue
      const m = new THREE.Mesh(geo, new THREE.MeshBasicMaterial({ color: tint(who), transparent: true, opacity: 0.45 - (tt - t) * 0.03, depthWrite: false }))
      m.rotation.x = -Math.PI / 2
      m.position.set(this.X(c), 0.02 + (tt - t) * 0.001, this.Z(r))
      this.heat.add(m)
    }
  }

  fly(pos: THREE.Vector3, target: THREE.Vector3) {
    this.tween = { p0: this.camera.position.clone(), t0: this.controls.target.clone(), p1: pos, t1: target, start: performance.now() }
  }
  flyHome() { this.fly(this.home.pos.clone(), this.home.target.clone()) }
  flyTo(center: THREE.Vector3, dist: number) { this.fly(center.clone().add(new THREE.Vector3(0, dist * 0.8, dist * 0.9)), center.clone()) }
  flyToArea(name: string) { const a = this.areas.find((x) => x.name === name); if (a) this.flyTo(a.center, 10) }
  flyToRack(id: string) {
    const o = this.racks.get(id)
    if (!o) return
    const fz = o.rack.face === 'N' ? -1 : 1
    this.fly(new THREE.Vector3(o.g.position.x + 2, 5, o.g.position.z + fz * 10), new THREE.Vector3(o.g.position.x, 1, o.g.position.z))
  }
  flyToRobot(id: string) {
    const o = this.robots.get(id)
    if (!o) return
    this.fly(new THREE.Vector3(o.g.position.x + 4, 10, o.g.position.z + 9), o.g.position.clone())
  }

  setDrawer(px: number) { this.drawerPx = px; this.resize() }

  resize() {
    const w = this.canvas.clientWidth, h = this.canvas.clientHeight
    if (!w || !h) return
    this.renderer.setSize(w, h, false)
    const D = this.drawerPx // shift the render up so the warehouse stays visible above the drawer
    this.camera.aspect = w / (h + D)
    if (D) this.camera.setViewOffset(w, h + D, 0, D, w, h)
    else this.camera.clearViewOffset()
    this.camera.updateProjectionMatrix()
  }

  private pick(e: PointerEvent) {
    const b = this.canvas.getBoundingClientRect()
    const mouse = new THREE.Vector2(((e.clientX - b.left) / b.width) * 2 - 1, -((e.clientY - b.top) / b.height) * 2 + 1)
    this.ray.setFromCamera(mouse, this.camera)
    const robotHit = this.ray.intersectObjects([...this.robots.values()].map((o) => o.g), true)[0]
    if (robotHit?.object.parent?.userData.robotId) return this.cb.onRobot(robotHit.object.parent.userData.robotId)
    const hit = this.ray.intersectObjects([...this.racks.values()].map((o) => o.hit))[0]
    if (hit) this.cb.onRack(hit.object.userData.rackId)
  }

  private place(el: HTMLElement, v: THREE.Vector3) {
    const p = v.clone().project(this.camera)
    const vis = p.z < 1 && Math.abs(p.x) < 1.1 && Math.abs(p.y) < 1.1
    el.style.display = vis ? '' : 'none'
    if (vis) {
      el.style.left = `${((p.x + 1) / 2) * this.canvas.clientWidth}px`
      el.style.top = `${((1 - p.y) / 2) * this.canvas.clientHeight}px`
    }
  }

  private loop = () => {
    this.raf = requestAnimationFrame(this.loop)
    const dt = this.clock.getDelta()
    const k = Math.min(1, dt * 6)
    if (this.canvas.width !== Math.floor(this.canvas.clientWidth * this.renderer.getPixelRatio())) this.resize()
    if (this.tween) {
      const q = Math.min(1, (performance.now() - this.tween.start) / 900), e = 1 - Math.pow(1 - q, 3)
      this.camera.position.lerpVectors(this.tween.p0, this.tween.p1, e)
      this.controls.target.lerpVectors(this.tween.t0, this.tween.t1, e)
      if (q === 1) this.tween = null
    }
    for (const o of this.racks.values()) {
      o.lift += (o.liftTo - o.lift) * k
      o.fade += (o.fadeTo - o.fade) * k
      o.g.position.y = o.lift
      const op = o.fade * (this.view.xray ? 0.2 : 1)
      for (const m of o.mats) { m.opacity = op; m.depthWrite = op > 0.9 }
      o.boxMat.opacity = o.fade * (this.view.xray ? 0.3 : 1)
      o.boxMat.depthWrite = o.boxMat.opacity > 0.9
      o.label.classList.toggle('dim', o.fade < 0.5)
      this.place(o.label, new THREE.Vector3(o.g.position.x, LEVEL_H * 4 + o.lift + 0.5, o.g.position.z))
    }
    for (const a of this.areas) { // area signs step back while a rack is open, so they never cover it
      this.place(a.label, a.center)
      if (this.view.selRack) a.label.style.display = 'none'
    }
    const st = useStore.getState()
    const frame = this.view.viewTick != null ? st.history.find((h) => h.t === this.view.viewTick) : null
    const f = frame ? 1 : tickFraction()
    for (const [id, o] of this.robots) {
      const r = st.robots[id]
      if (!r) continue
      const cell = frame?.robots[id]?.cell ?? r.cell
      const prev = frame ? cell : st.prevCells[id] ?? cell
      const state = frame?.robots[id]?.state ?? r.state
      const x = this.X(prev[1] + (cell[1] - prev[1]) * f), z = this.Z(prev[0] + (cell[0] - prev[0]) * f)
      if (cell[0] !== prev[0] || cell[1] !== prev[1]) o.heading = Math.atan2(cell[1] - prev[1], cell[0] - prev[0])
      o.g.position.set(x, 0, z)
      const turn = Math.atan2(Math.sin(o.heading - o.g.rotation.y), Math.cos(o.heading - o.g.rotation.y))
      o.g.rotation.y += turn * Math.min(1, dt * 8)
      const color = STATE_COLORS[r.paused ? 'WAITING' : state]
      ;(o.lamp.material as THREE.MeshStandardMaterial).color.set(color)
      ;(o.lamp.material as THREE.MeshStandardMaterial).emissive.set(color)
      const forkY = r.mission === 'picking' && !frame ? 0.4 + 1.6 * Math.min(1, r.pick_progress * 2) : 0.4
      o.fork.position.y += (forkY - o.fork.position.y) * Math.min(1, dt * 5)
      o.tote.visible = !frame && (r.mission === 'to_pack' || r.mission === 'putaway')
      o.tote.position.y = o.fork.position.y + 0.2
      o.label.textContent = id
      o.label.style.background = state === 'OFFLINE' ? '#fee2e2' : r.paused || state === 'WAITING' ? '#f3e8ff' : '#ffffff'
      o.label.style.visibility = this.view.riding === id ? 'hidden' : ''
      this.place(o.label, new THREE.Vector3(x, 1.55, z))
    }
    if (this.view.riding && this.robots.has(this.view.riding)) {
      const o = this.robots.get(this.view.riding)!
      const fwd = new THREE.Vector3(Math.sin(o.g.rotation.y), 0, Math.cos(o.g.rotation.y))
      this.camera.position.lerp(o.g.position.clone().addScaledVector(fwd, -3.6).add(new THREE.Vector3(0, 2.4, 0)), Math.min(1, dt * 4))
      this.controls.target.lerp(o.g.position.clone().addScaledVector(fwd, 3).add(new THREE.Vector3(0, 0.5, 0)), Math.min(1, dt * 4))
      this.camera.lookAt(this.controls.target)
    } else this.controls.update()
    this.renderer.render(this.scene, this.camera)
  }

  dispose() {
    cancelAnimationFrame(this.raf)
    this.controls.dispose()
    this.renderer.dispose()
    this.labels.innerHTML = ''
  }
}
