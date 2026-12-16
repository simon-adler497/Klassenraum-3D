import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { RoomEnvironment } from 'three/examples/jsm/environments/RoomEnvironment.js';

/* ============================================================================
   KLASSENRAUM-PLANER 3D — BLENDER PBR EDITION
   Exakter Maßstab: 75 m² (Breite X = 7.5 m, Tiefe Z = 10.0 m, Höhe Y = 3.2 m)
   ============================================================================ */

const ROOM_W = 7.5;
const ROOM_D = 10.0;
const ROOM_H = 3.2;
const HALF_W = ROOM_W / 2; // 3.75 m
const HALF_D = ROOM_D / 2; // 5.00 m

const SILL_TOP_Y = 0.92;
const SILL_INNER_X = -HALF_W + 0.34; // -3.41 m
const BASE_URL = (import.meta.env.BASE_URL || './').replace(/\/?$/, '/');
const IS_TOUCH_DEVICE = window.matchMedia && window.matchMedia('(pointer: coarse)').matches;

// Metadaten der 18 Möbeltypen (1:1 zum Original)
const FURNITURE_META = {
    student_desk:  { label: 'Schülertisch (75×65)', colorable: false, surfaceTop: 0.74 },
    student_chair: { label: 'Schülerstuhl', colorable: true, isChair: true, defaultColor: '#1d4ed8' },
    teacher_desk:  { label: 'Lehrerpult (120×70)', colorable: false, surfaceTop: 0.76 },
    teacher_chair: { label: 'Lehrerstuhl', colorable: true, isChair: true, defaultColor: '#1d4ed8' },
    station_table: { label: 'Stationentisch', colorable: false, surfaceTop: 0.74 },
    round_table:   { label: 'Rundtisch', colorable: false, surfaceTop: 0.74 },
    standing_desk: { label: 'Stehtisch', colorable: false, surfaceTop: 1.05 },
    laptop:        { label: 'Laptop', colorable: true, placeable: true, isDevice: true, defaultColor: '#64748b' },
    ipad:          { label: 'iPad / Tablet', colorable: true, placeable: true, isDevice: true, defaultColor: '#334155' },
    plant_large:   { label: 'Zimmerpflanze groß', colorable: true, placeable: true, scalable: true, defaultColor: '#b45309' },
    plant_small:   { label: 'Zimmerpflanze klein', colorable: true, placeable: true, scalable: true, defaultColor: '#d97706' },
    beanbag:       { label: 'Sitzsack', colorable: true, defaultColor: '#0f766e' },
    stool:         { label: 'Hocker', colorable: true, defaultColor: '#d97706' },
    rug:           { label: 'Teppich', colorable: true, defaultColor: '#64748b' },
    cart:          { label: 'Material-Rollwagen', colorable: false, surfaceTop: 0.86 },
    divider:       { label: 'Raumteiler', colorable: true, defaultColor: '#475569' },
    bin_paper:     { label: 'Papiermüll', colorable: true, defaultColor: '#2563eb' },
    bin_residual:  { label: 'Restmüll', colorable: true, defaultColor: '#475569' },
    folder_set:    { label: 'Ordner-Set', colorable: true, placeable: true, shelfPlaceable: true, defaultColor: '#1e3a8a' },
    book_stack:    { label: 'Bücherstapel', colorable: true, placeable: true, shelfPlaceable: true, defaultColor: '#b91c1c' },
    storage_box:   { label: 'Aufbewahrungskiste', colorable: true, placeable: true, shelfPlaceable: true, defaultColor: '#d97706' }
};

const SHELF_TIERS = [0.085, 0.455, 0.815, 1.215, 1.615];

const ROOM_ASSET_KEYS = [
    'room_floor',
    'room_wall_front',
    'room_wall_back',
    'room_wall_left',
    'room_wall_right',
    'room_beamer',
    'sliding_board_frame'
];

const INITIAL_FURNITURE_KEYS = [
    'student_desk',
    'student_chair',
    'teacher_desk',
    'teacher_chair',
    'bin_paper',
    'bin_residual',
    'plant_small',
    'plant_large'
];

// Asset-Cache (geladen aus Blender-.glb-Dateien)
const loadedAssets = {};
const assetLoadPromises = {};
let sharedGltfLoader = null;
let pinboardMaterial = null;

// Globale Three.js-Variablen
let scene, camera, renderer, camCtrl;
let roomGroup, furnitureGroup, postersGroup, helpersGroup, measureGroup;
let wallGroups = {};
let floorGridHelper = null;
let alignGuideX = null;
let alignGuideZ = null;

// Interaktions-Status
let editMode = true;
let multiSelectMode = false;
let showNames = true;
let gridSnap = 0; // 0 = Aus, 0.05 = 5 cm, 0.10 = 10 cm
let measureMode = false;
let activeTouchCount = 0;

let furnitureItems = [];
let posterItems = [];
let writableBoards = {};
let slidingBoards = [];
let selectedItems = [];
let selectedPoster = null;
let selectionBoxes = [];

// Undo / Redo History
const MAX_HISTORY = 40;
let undoStack = [];
let redoStack = [];
let isRestoringHistory = false;

// Dragging & Raycasting
const raycaster = new THREE.Raycaster();
const pointerNDC = new THREE.Vector2();
const dragPlane = new THREE.Plane(new THREE.Vector3(0, 1, 0), 0);
let isDraggingItem = false;
let didMoveDuringDrag = false;
let dragStartWorld = new THREE.Vector3();
let dragItemOffsets = [];
let isDraggingPoster = false;
let pointerDownPos = { x: 0, y: 0 };
let lastClickTime = 0;

// Maßband-Status
let measureStartPoint = null;
let measurePreviewLine = null;
let measurePreviewDot = null;
let measurePreviewLabel = null;
let measurements = []; // { id, p1, p2, group, labelEl }

// Namens-Labels Cache
const labelDOMMap = new Map();
const tempProjVec = new THREE.Vector3();

// Whiteboard-Editor Status
let activeBoardId = null;
let boardTool = 'pen';
let isDrawingBoard = false;

// Hochgeladenes Plakatbild
let pendingPosterImageData = null;

/* ============================================================================
   SMOOTH ORBIT CONTROLLER
   ============================================================================ */
class SmoothOrbitController {
    constructor(cam, dom) {
        this.camera = cam;
        this.dom = dom;
        this.enabled = true;
        this.target = new THREE.Vector3(0, 0.85, 0.2);
        this.spherical = new THREE.Spherical(12.2, 0.92, 0.0);
        this.targetSpherical = this.spherical.clone();
        this.desiredTarget = this.target.clone();
        this.isRotating = false;
        this.isPanning = false;
        this.lastX = 0;
        this.lastY = 0;
        this.pinchDist = 0;
        this.twoFingerMidX = 0;
        this.twoFingerMidY = 0;

        this.bindEvents();
        this.applyImmediate();
    }

    setPose(pos, lookAt) {
        this.desiredTarget.copy(lookAt);
        const offset = new THREE.Vector3().subVectors(pos, lookAt);
        this.targetSpherical.setFromVector3(offset);
        this.targetSpherical.phi = THREE.MathUtils.clamp(this.targetSpherical.phi, 0.05, Math.PI / 2 - 0.02);
        this.targetSpherical.radius = THREE.MathUtils.clamp(this.targetSpherical.radius, 1.8, 24);
    }

    applyImmediate() {
        this.target.copy(this.desiredTarget);
        this.spherical.copy(this.targetSpherical);
        const offset = new THREE.Vector3().setFromSpherical(this.spherical);
        this.camera.position.copy(this.target).add(offset);
        this.camera.lookAt(this.target);
    }

    update() {
        const damp = 0.14;
        this.target.lerp(this.desiredTarget, damp);
        this.spherical.radius += (this.targetSpherical.radius - this.spherical.radius) * damp;
        this.spherical.phi += (this.targetSpherical.phi - this.spherical.phi) * damp;
        let dTheta = this.targetSpherical.theta - this.spherical.theta;
        while (dTheta > Math.PI) dTheta -= Math.PI * 2;
        while (dTheta < -Math.PI) dTheta += Math.PI * 2;
        this.spherical.theta += dTheta * damp;

        const offset = new THREE.Vector3().setFromSpherical(this.spherical);
        this.camera.position.copy(this.target).add(offset);
        this.camera.lookAt(this.target);
        this.camera.updateMatrixWorld();
    }

    bindEvents() {
        this.dom.addEventListener('contextmenu', e => e.preventDefault());

        this.dom.addEventListener('pointerdown', e => {
            if (e.button === 2 || e.button === 1) {
                this.isPanning = true;
                this.lastX = e.clientX;
                this.lastY = e.clientY;
                return;
            }
            if (e.button === 0 && this.enabled && !measureMode) {
                this.isRotating = true;
                this.lastX = e.clientX;
                this.lastY = e.clientY;
            }
        });

        window.addEventListener('pointermove', e => {
            if (!this.isRotating && !this.isPanning) return;
            const dx = e.clientX - this.lastX;
            const dy = e.clientY - this.lastY;
            this.lastX = e.clientX;
            this.lastY = e.clientY;

            if (this.isRotating) {
                this.targetSpherical.theta -= dx * 0.0065;
                this.targetSpherical.phi = THREE.MathUtils.clamp(
                    this.targetSpherical.phi - dy * 0.0065,
                    0.06,
                    Math.PI / 2 - 0.02
                );
            } else if (this.isPanning) {
                const panSpeed = this.targetSpherical.radius * 0.0014;
                const right = new THREE.Vector3().setFromMatrixColumn(this.camera.matrix, 0);
                const forward = new THREE.Vector3().crossVectors(this.camera.up, right).normalize();
                this.desiredTarget.addScaledVector(right, -dx * panSpeed);
                this.desiredTarget.addScaledVector(forward, dy * panSpeed);
                this.desiredTarget.x = THREE.MathUtils.clamp(this.desiredTarget.x, -4.5, 4.5);
                this.desiredTarget.z = THREE.MathUtils.clamp(this.desiredTarget.z, -5.5, 5.5);
            }
        });

        window.addEventListener('pointerup', () => {
            this.isRotating = false;
            this.isPanning = false;
        });

        this.dom.addEventListener('wheel', e => {
            e.preventDefault();
            const factor = e.deltaY > 0 ? 1.09 : 0.91;
            this.targetSpherical.radius = THREE.MathUtils.clamp(this.targetSpherical.radius * factor, 1.8, 24);
        }, { passive: false });

        this.dom.addEventListener('touchstart', e => {
            activeTouchCount = e.touches.length;
            if (e.touches.length === 2) {
                // Bei 2 Fingern sofort laufendes 1-Finger-Drehen / Objekt-Ziehen abbrechen -> sauberes Zoom + Pan!
                this.isRotating = false;
                this.isPanning = false;
                isDraggingItem = false;
                isDraggingPoster = false;
                hideAlignmentGuides();
                this.pinchDist = Math.hypot(
                    e.touches[0].clientX - e.touches[1].clientX,
                    e.touches[0].clientY - e.touches[1].clientY
                );
                this.twoFingerMidX = (e.touches[0].clientX + e.touches[1].clientX) * 0.5;
                this.twoFingerMidY = (e.touches[0].clientY + e.touches[1].clientY) * 0.5;
            }
        }, { passive: true });

        this.dom.addEventListener('touchmove', e => {
            if (e.touches.length === 2) {
                e.preventDefault();
                const d = Math.hypot(
                    e.touches[0].clientX - e.touches[1].clientX,
                    e.touches[0].clientY - e.touches[1].clientY
                );
                if (this.pinchDist > 0 && d > 0) {
                    const ratio = this.pinchDist / d;
                    this.targetSpherical.radius = THREE.MathUtils.clamp(this.targetSpherical.radius * ratio, 1.8, 24);
                }
                this.pinchDist = d;

                const mx = (e.touches[0].clientX + e.touches[1].clientX) * 0.5;
                const my = (e.touches[0].clientY + e.touches[1].clientY) * 0.5;
                const dx = mx - this.twoFingerMidX;
                const dy = my - this.twoFingerMidY;
                this.twoFingerMidX = mx;
                this.twoFingerMidY = my;

                const panSpeed = this.targetSpherical.radius * 0.0014;
                const right = new THREE.Vector3().setFromMatrixColumn(this.camera.matrix, 0);
                const forward = new THREE.Vector3().crossVectors(this.camera.up, right).normalize();
                this.desiredTarget.addScaledVector(right, -dx * panSpeed);
                this.desiredTarget.addScaledVector(forward, dy * panSpeed);
                this.desiredTarget.x = THREE.MathUtils.clamp(this.desiredTarget.x, -4.5, 4.5);
                this.desiredTarget.z = THREE.MathUtils.clamp(this.desiredTarget.z, -5.5, 5.5);
            }
        }, { passive: false });

        this.dom.addEventListener('touchend', e => {
            activeTouchCount = e.touches.length;
            if (e.touches.length < 2) {
                this.pinchDist = 0;
            }
        }, { passive: true });
    }
}

/* ============================================================================
   TOAST NOTIFICATION
   ============================================================================ */
let toastTimer = null;
function showToast(msg) {
    const el = document.getElementById('toast');
    if (!el) return;
    el.textContent = msg;
    el.style.opacity = '1';
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => { el.style.opacity = '0'; }, 2200);
}

/* ============================================================================
   ASSET LOADING (SCHNELLER START + HINTERGRUND-PRELOAD)
   ============================================================================ */
function loadSingleAsset(key, onDone = null) {
    if (loadedAssets[key]) return Promise.resolve(loadedAssets[key]);
    if (assetLoadPromises[key]) return assetLoadPromises[key];
    if (!sharedGltfLoader) sharedGltfLoader = new GLTFLoader();

    const url = `${BASE_URL}assets/models/${key}.glb`;
    const p = sharedGltfLoader.loadAsync(url).then((gltf) => {
        const root = gltf.scene;
        root.traverse((obj) => {
            if (obj.isMesh) {
                const matName = obj.material?.name || '';
                const isGlass = matName.includes('Glass') || obj.material?.transparent;
                obj.castShadow = !isGlass;
                obj.receiveShadow = !isGlass;
                if (isGlass && obj.material) {
                    obj.material.transparent = true;
                    obj.material.opacity = 0.22;
                    obj.material.depthWrite = false;
                }
            }
        });
        loadedAssets[key] = root;
        if (onDone) onDone(`Modell geladen: ${key}.glb`);
        return root;
    }).catch((err) => {
        console.error(`Failed to load ${url}:`, err);
        if (onDone) onDone(`Fehler bei ${key}.glb`);
        return null;
    });

    assetLoadPromises[key] = p;
    return p;
}

async function preloadInitialAssets() {
    const texLoader = new THREE.TextureLoader();

    const priorityKeys = [...ROOM_ASSET_KEYS, ...INITIAL_FURNITURE_KEYS];
    let doneCount = 0;
    const totalCount = priorityKeys.length + 1;

    const updateProgress = (label) => {
        doneCount++;
        const pct = Math.min(100, Math.round((doneCount / totalCount) * 100));
        const bar = document.getElementById('loading-bar');
        const st = document.getElementById('loading-status');
        if (bar) bar.style.width = `${pct}%`;
        if (st) st.textContent = label;
    };

    // Pinboard PBR material (for flippable sliding boards)
    const pinAlb = texLoader.load(`${BASE_URL}assets/textures/pinboard_felt_albedo.png`);
    pinAlb.colorSpace = THREE.SRGBColorSpace;
    pinAlb.wrapS = pinAlb.wrapT = THREE.RepeatWrapping;
    pinAlb.repeat.set(2, 2);
    const pinRough = texLoader.load(`${BASE_URL}assets/textures/pinboard_felt_rough.png`);
    pinRough.wrapS = pinRough.wrapT = THREE.RepeatWrapping;
    pinRough.repeat.set(2, 2);
    const pinNorm = texLoader.load(`${BASE_URL}assets/textures/pinboard_felt_normal.png`);
    pinNorm.wrapS = pinNorm.wrapT = THREE.RepeatWrapping;
    pinNorm.repeat.set(2, 2);

    pinboardMaterial = new THREE.MeshStandardMaterial({
        map: pinAlb,
        roughnessMap: pinRough,
        normalMap: pinNorm,
        normalScale: new THREE.Vector2(0.7, 0.7),
        roughness: 0.92,
    });
    updateProgress('PBR-Materialien geladen…');

    await Promise.all(priorityKeys.map((key) => loadSingleAsset(key, updateProgress)));
}

function preloadRemainingAssetsInBackground() {
    const remaining = Object.keys(FURNITURE_META).filter(k => !loadedAssets[k]);
    // Sequenziell in kleinen Batches laden, damit der Viewport butterweich bleibt
    (async () => {
        for (const key of remaining) {
            await loadSingleAsset(key);
        }
    })();
}

function cloneAsset(key, colorHex = null) {
    const template = loadedAssets[key];
    if (!template) {
        console.warn('Missing asset:', key);
        return new THREE.Group();
    }
    const clone = template.clone(true);
    const colorMaterials = [];

    clone.traverse((obj) => {
        if (!obj.isMesh) return;
        const mats = Array.isArray(obj.material) ? obj.material : [obj.material];
        let changed = false;
        const nextMats = mats.map((m) => {
            if (m && m.name && m.name.startsWith('Colorable_')) {
                const clonedMat = m.clone();
                if (colorHex) clonedMat.color.set(colorHex);
                colorMaterials.push(clonedMat);
                changed = true;
                return clonedMat;
            }
            return m;
        });
        if (changed) {
            obj.material = Array.isArray(obj.material) ? nextMats : nextMats[0];
        }
    });

    clone.userData.colorMaterials = colorMaterials;
    return clone;
}

/* ============================================================================
   THREE.JS SZENE & WARME FOTOREALISTISCHE SCHUL-BELEUCHTUNG
   ============================================================================ */
function initScene() {
    const container = document.getElementById('canvas-container');
    scene = new THREE.Scene();
    scene.background = new THREE.Color(0xdbe6f0);

    camera = new THREE.PerspectiveCamera(42, container.clientWidth / container.clientHeight, 0.08, 90);

    renderer = new THREE.WebGLRenderer({
        antialias: true,
        preserveDrawingBuffer: true,
        powerPreference: 'high-performance'
    });
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    renderer.setSize(container.clientWidth, container.clientHeight);
    renderer.shadowMap.enabled = true;
    renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1.08;
    renderer.outputColorSpace = THREE.SRGBColorSpace;
    container.appendChild(renderer.domElement);

    // Subtle procedural IBL reflections (makes chrome, brushed steel, porcelain, oak & glass gleam!)
    const pmrem = new THREE.PMREMGenerator(renderer);
    scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
    scene.environmentIntensity = 0.45;
    pmrem.dispose();

    // 1) Warmes Sonnenlicht durch die 9 linken Holzfenster (+X Richtung)
    const sunLight = new THREE.DirectionalLight(0xfff0d6, 2.35);
    sunLight.position.set(-11.5, 8.2, -2.4);
    sunLight.target.position.set(1.2, 0.5, 0.4);
    sunLight.castShadow = true;
    const shadowRes = IS_TOUCH_DEVICE ? 1536 : 2048;
    sunLight.shadow.mapSize.set(shadowRes, shadowRes);
    sunLight.shadow.camera.near = 2.0;
    sunLight.shadow.camera.far = 26.0;
    sunLight.shadow.camera.left = -8.5;
    sunLight.shadow.camera.right = 8.5;
    sunLight.shadow.camera.top = 8.5;
    sunLight.shadow.camera.bottom = -8.5;
    sunLight.shadow.bias = -0.00045;
    sunLight.shadow.normalBias = 0.022;
    scene.add(sunLight);
    scene.add(sunLight.target);

    // 2) Natürliches Himmels- und Boden-Bounce-Licht
    const hemi = new THREE.HemisphereLight(0xeef6ff, 0xd8c3a5, 0.82);
    scene.add(hemi);

    // 3) Warmes, weiches Decken- & Aufhelllicht für die rechte Einbauwand & Backsteinwand
    const fillLight = new THREE.DirectionalLight(0xfff7eb, 0.65);
    fillLight.position.set(6.5, 7.0, 5.5);
    scene.add(fillLight);

    const interiorPoint = new THREE.PointLight(0xfff4e0, 1.8, 16, 1.4);
    interiorPoint.position.set(0.5, 2.95, 0.0);
    scene.add(interiorPoint);

    // Gruppen
    roomGroup = new THREE.Group();
    furnitureGroup = new THREE.Group();
    postersGroup = new THREE.Group();
    helpersGroup = new THREE.Group();
    measureGroup = new THREE.Group();
    scene.add(roomGroup, furnitureGroup, postersGroup, helpersGroup, measureGroup);

    // Optionales Boden-Ausrichtungsraster (versteckt solange Raster = Aus)
    floorGridHelper = createFloorGrid(0.5);
    floorGridHelper.visible = false;
    helpersGroup.add(floorGridHelper);

    // Dynamische Ausrichtungslinien beim Ziehen (X und Z)
    const guideMat = new THREE.LineBasicMaterial({ color: 0x2563eb, transparent: true, opacity: 0.75 });
    alignGuideX = new THREE.Line(
        new THREE.BufferGeometry().setFromPoints([new THREE.Vector3(-HALF_W, 0.015, 0), new THREE.Vector3(HALF_W, 0.015, 0)]),
        guideMat
    );
    alignGuideZ = new THREE.Line(
        new THREE.BufferGeometry().setFromPoints([new THREE.Vector3(0, 0.015, -HALF_D), new THREE.Vector3(0, 0.015, HALF_D)]),
        guideMat
    );
    alignGuideX.visible = false;
    alignGuideZ.visible = false;
    helpersGroup.add(alignGuideX, alignGuideZ);

    camCtrl = new SmoothOrbitController(camera, renderer.domElement);
    camCtrl.enabled = !editMode;
    setCameraPreset('bird');
    camCtrl.applyImmediate();

    window.addEventListener('resize', onWindowResize);
}

function createFloorGrid(step) {
    const pts = [];
    const y = 0.005;
    for (let x = -HALF_W; x <= HALF_W + 0.001; x += step) {
        pts.push(new THREE.Vector3(x, y, -HALF_D), new THREE.Vector3(x, y, HALF_D));
    }
    for (let z = -HALF_D; z <= HALF_D + 0.001; z += step) {
        pts.push(new THREE.Vector3(-HALF_W, y, z), new THREE.Vector3(HALF_W, y, z));
    }
    const geo = new THREE.BufferGeometry().setFromPoints(pts);
    const mat = new THREE.LineBasicMaterial({ color: 0x3b82f6, transparent: true, opacity: 0.22 });
    return new THREE.LineSegments(geo, mat);
}

function onWindowResize() {
    const container = document.getElementById('canvas-container');
    if (!container) return;
    camera.aspect = container.clientWidth / container.clientHeight;
    camera.updateProjectionMatrix();
    renderer.setSize(container.clientWidth, container.clientHeight);
}

/* ============================================================================
   RAUM AUS BLENDER-MODULEN ZUSAMMENSETZEN + BESCHRIFTBARE WHITEBOARDS
   ============================================================================ */
function buildClassroomFromBlender() {
    // 1) Boden & Decken-Beamer (immer sichtbar)
    const floorObj = cloneAsset('room_floor');
    const beamerObj = cloneAsset('room_beamer');
    roomGroup.add(floorObj, beamerObj);

    // 2) Vorderwand
    const frontGroup = new THREE.Group();
    frontGroup.add(cloneAsset('room_wall_front'));
    wallGroups.front = frontGroup;

    // Beschreibbares Whiteboard vorne (sitzt bündig im Blender-Alurahmen bei z = -4.985)
    registerWritableBoard({
        id: 'wb_front',
        label: 'Whiteboard vorne (120×120 cm)',
        width: 1.20, height: 1.20, canvasW: 512, canvasH: 512,
        position: new THREE.Vector3(-2.35, 1.55, -HALF_D + 0.022),
        rotationY: 0,
        parent: frontGroup,
        hasBlenderFrame: true
    });

    // Beamer-Projektionsfläche (sitzt direkt unter dem Blender-Leinwandgehäuse)
    registerWritableBoard({
        id: 'wb_beamer',
        label: 'Beamer-Projektionsfläche',
        width: 2.60, height: 1.55, canvasW: 780, canvasH: 465,
        position: new THREE.Vector3(-0.15, 1.75, -HALF_D + 0.014),
        rotationY: 0,
        isBeamerSurface: true,
        parent: frontGroup,
        hasBlenderFrame: true
    });
    roomGroup.add(frontGroup);

    // 3) Rückwand (Backstein)
    const backGroup = new THREE.Group();
    backGroup.add(cloneAsset('room_wall_back'));
    wallGroups.back = backGroup;

    registerWritableBoard({
        id: 'wb_back',
        label: 'Großes Whiteboard hinten (4,0×1,2 m)',
        width: 4.0, height: 1.20, canvasW: 1000, canvasH: 300,
        position: new THREE.Vector3(-0.75, 1.50, HALF_D - 0.022),
        rotationY: Math.PI,
        parent: backGroup,
        hasBlenderFrame: true
    });
    roomGroup.add(backGroup);

    // 4) Linke Fensterwand
    const leftGroup = new THREE.Group();
    leftGroup.add(cloneAsset('room_wall_left'));
    wallGroups.left = leftGroup;
    roomGroup.add(leftGroup);

    // 5) Rechte Einbauwand + 4 verschiebbare & wendbare Blender-Boards
    const rightGroup = new THREE.Group();
    rightGroup.add(cloneAsset('room_wall_right'));
    wallGroups.right = rightGroup;

    slidingBoards = [];
    const boardSlotPositions = [-1.82, -0.62, 0.58, 1.78];
    boardSlotPositions.forEach((bz, idx) => {
        const sb = registerWritableBoard({
            id: `wb_slide_${idx + 1}`,
            label: `Schiebe-Board ${idx + 1} (104×120 cm)`,
            width: 1.04, height: 1.20, canvasW: 468, canvasH: 540,
            position: new THREE.Vector3(HALF_W - 0.018, 1.37, bz),
            rotationY: -Math.PI / 2,
            isSliding: true,
            isPinboard: (idx === 1),
            baseZ: bz,
            slideOffset: 0,
            parent: rightGroup,
            useSlidingFrameModel: true
        });
        slidingBoards.push(sb);
    });
    roomGroup.add(rightGroup);
    buildSlidingBoardControls();
}

function registerWritableBoard(cfg) {
    const drawCanvas = document.createElement('canvas');
    drawCanvas.width = cfg.canvasW;
    drawCanvas.height = cfg.canvasH;
    const ctx = drawCanvas.getContext('2d');
    ctx.fillStyle = cfg.isBeamerSurface ? '#fbfcfe' : '#f8fafc';
    ctx.fillRect(0, 0, drawCanvas.width, drawCanvas.height);

    const wbTex = new THREE.CanvasTexture(drawCanvas);
    wbTex.colorSpace = THREE.SRGBColorSpace;
    const wbMat = new THREE.MeshStandardMaterial({
        map: wbTex,
        roughness: cfg.isBeamerSurface ? 0.65 : 0.24,
        metalness: 0.02
    });
    const pinMat = pinboardMaterial || new THREE.MeshStandardMaterial({ color: 0x2f6b3f, roughness: 0.92 });

    const group = new THREE.Group();
    group.position.copy(cfg.position);
    group.rotation.y = cfg.rotationY || 0;

    if (cfg.useSlidingFrameModel) {
        const frameModel = cloneAsset('sliding_board_frame');
        group.add(frameModel);
    }

    const surface = new THREE.Mesh(
        new THREE.PlaneGeometry(cfg.width, cfg.height),
        cfg.isPinboard ? pinMat : wbMat
    );
    surface.position.z = cfg.useSlidingFrameModel ? 0.015 : 0.0;
    surface.receiveShadow = true;
    surface.userData = { isBoard: true, boardId: cfg.id };
    group.add(surface);

    cfg.parent.add(group);

    const boardObj = {
        ...cfg,
        canvas: drawCanvas,
        ctx,
        texture: wbTex,
        wbMat,
        pinMat,
        group,
        surface
    };
    writableBoards[cfg.id] = boardObj;
    return boardObj;
}

function buildSlidingBoardControls() {
    const container = document.getElementById('sliding-boards-controls');
    if (!container) return;
    container.innerHTML = '';
    slidingBoards.forEach((sb, idx) => {
        const row = document.createElement('div');
        row.className = 'p-2 rounded-xl bg-slate-50 border border-slate-200 space-y-1.5';
        if (sb.removed) {
            row.innerHTML = `
                <div class="flex items-center justify-between gap-2">
                    <span class="text-xs font-medium text-slate-400 line-through whitespace-nowrap">Board ${idx + 1}</span>
                    <button data-sb-toggle="${idx}" class="px-2 py-0.5 text-[10px] font-semibold rounded-md bg-blue-100 text-blue-700 hover:bg-blue-200 whitespace-nowrap">Wieder einhängen</button>
                </div>
            `;
        } else {
            row.innerHTML = `
                <div class="flex items-center justify-between gap-2">
                    <span class="text-xs font-semibold text-slate-700 whitespace-nowrap">Board ${idx + 1}</span>
                    <button data-sb-toggle="${idx}" class="px-2 py-0.5 text-[10px] font-semibold rounded-md bg-red-100 text-red-600 hover:bg-red-200 whitespace-nowrap">Entfernen</button>
                </div>
                <div class="grid grid-cols-2 gap-1">
                    <button data-sb-write="${sb.id}" class="py-1 text-[10px] font-semibold rounded-md bg-blue-100 text-blue-700 hover:bg-blue-200">Schreiben</button>
                    <button data-sb-flip="${idx}" class="py-1 text-[10px] font-semibold rounded-md ${sb.isPinboard ? 'bg-emerald-600 text-white' : 'bg-slate-200 text-slate-700'}">${sb.isPinboard ? 'Pinnwand' : 'Tafel'}</button>
                </div>
                <input data-sb-slide="${idx}" type="range" min="-60" max="60" value="${Math.round(sb.slideOffset * 100)}" class="w-full accent-blue-600">
            `;
        }
        container.appendChild(row);
    });

    container.querySelectorAll('[data-sb-toggle]').forEach(btn => {
        btn.addEventListener('click', () => {
            const i = Number(btn.dataset.sbToggle);
            const sb = slidingBoards[i];
            sb.removed = !sb.removed;
            sb.group.visible = !sb.removed;
            buildSlidingBoardControls();
            showToast(sb.removed ? `Schiebe-Board ${i + 1} entfernt` : `Schiebe-Board ${i + 1} wieder eingehängt`);
        });
    });
    container.querySelectorAll('[data-sb-write]').forEach(btn => {
        btn.addEventListener('click', () => openBoardEditor(btn.dataset.sbWrite));
    });
    container.querySelectorAll('[data-sb-flip]').forEach(btn => {
        btn.addEventListener('click', () => {
            const i = Number(btn.dataset.sbFlip);
            const sb = slidingBoards[i];
            sb.isPinboard = !sb.isPinboard;
            sb.surface.material = sb.isPinboard ? sb.pinMat : sb.wbMat;
            buildSlidingBoardControls();
            showToast(`Board ${i + 1}: jetzt ${sb.isPinboard ? 'Grüne Pinnwand' : 'Whiteboard'}`);
        });
    });
    container.querySelectorAll('[data-sb-slide]').forEach(inp => {
        inp.addEventListener('input', () => {
            const i = Number(inp.dataset.sbSlide);
            const sb = slidingBoards[i];
            sb.slideOffset = Number(inp.value) / 100;
            sb.group.position.z = THREE.MathUtils.clamp(sb.baseZ + sb.slideOffset, -1.90, 1.85);
        });
    });
}

/* ============================================================================
   MÖBEL HINZUFÜGEN & STANDARD-EINRICHTUNG
   ============================================================================ */
function addFurnitureItem(type, opts = {}) {
    const meta = FURNITURE_META[type];
    if (!meta) return null;
    const color = opts.color || meta.defaultColor || '#1d4ed8';
    const mesh = cloneAsset(type, meta.colorable ? color : null);

    const x = opts.x !== undefined ? opts.x : (-0.15 + (Math.random() - 0.5) * 0.7);
    const z = opts.z !== undefined ? opts.z : (-3.75 + (Math.random() - 0.5) * 0.5);
    const y = opts.y !== undefined ? opts.y : 0;
    const rotY = opts.rotY !== undefined ? opts.rotY : 0;
    const scale = opts.scale !== undefined ? opts.scale : 1;

    mesh.position.set(x, y, z);
    mesh.rotation.y = rotY;
    mesh.scale.setScalar(scale);

    const item = {
        id: opts.id || ('item_' + Math.random().toString(36).slice(2, 9)),
        type,
        color,
        scale,
        studentName: opts.studentName || '',
        mesh
    };
    mesh.userData.furnitureItem = item;
    furnitureGroup.add(mesh);
    furnitureItems.push(item);

    if (!opts.silent) {
        selectSingleItem(item);
        pushHistory();
        showToast(`${meta.label} hinzugefügt`);
    }
    return item;
}

function clearAllFurniture() {
    clearSelection();
    furnitureItems.forEach(it => furnitureGroup.remove(it.mesh));
    furnitureItems = [];
    labelDOMMap.forEach(el => el.remove());
    labelDOMMap.clear();
}

function clearAllPosters() {
    selectedPoster = null;
    posterItems.forEach(p => postersGroup.remove(p.mesh));
    posterItems = [];
    renderPosterList();
}

function setupInitialClassroom() {
    clearAllFurniture();

    // Lehrerpult vorne links + Lehrerstuhl (mit Armlehnen)
    addFurnitureItem('teacher_desk', { x: -2.35, z: -3.75, rotY: 0, silent: true });
    addFurnitureItem('teacher_chair', { x: -2.35, z: -4.22, rotY: Math.PI, silent: true });

    // 2 Mülleimer unter dem Waschbecken in der Nische
    addFurnitureItem('bin_paper', { x: HALF_W + 0.30, z: -4.60, rotY: 0, color: '#2563eb', silent: true });
    addFurnitureItem('bin_residual', { x: HALF_W + 0.30, z: -4.25, rotY: 0, color: '#475569', silent: true });

    // 3 Zweierreihen × 5 Tiefen = 30 Schülertische & 30 Freischwinger
    const colXs = [-2.25, -0.10, 2.05];
    const rowZs = [-2.20, -0.80, 0.60, 2.00, 3.40];
    colXs.forEach(cx => {
        rowZs.forEach(rz => {
            [-0.385, 0.385].forEach(dx => {
                addFurnitureItem('student_desk', { x: cx + dx, z: rz, rotY: 0, silent: true });
                addFurnitureItem('student_chair', { x: cx + dx, z: rz + 0.48, rotY: 0, silent: true });
            });
        });
    });

    // Eine kleine Pflanze auf der Fensterbank & eine große Pflanze hinten links als gemütlicher Start-Akzent
    addFurnitureItem('plant_small', { x: SILL_INNER_X - 0.14, y: SILL_TOP_Y, z: -0.20, silent: true });
    addFurnitureItem('plant_large', { x: -3.15, y: 0, z: 4.45, scale: 1.05, silent: true });

    // Initialzustand in Undo-History speichern
    undoStack = [];
    redoStack = [];
    pushHistory();
}

/* ============================================================================
   UNDO / REDO HISTORY STACK (Strg+Z / Strg+Y)
   ============================================================================ */
function capturePlanSnapshot() {
    return JSON.stringify({
        furniture: furnitureItems.map(i => ({
            id: i.id,
            type: i.type,
            color: i.color,
            scale: i.scale,
            studentName: i.studentName,
            x: i.mesh.position.x,
            y: i.mesh.position.y,
            z: i.mesh.position.z,
            rotY: i.mesh.rotation.y
        })),
        posters: posterItems.map(p => ({
            id: p.id,
            wall: p.wall,
            shape: p.shape || 'rect',
            rotDeg: p.rotDeg || 0,
            w: p.w,
            h: p.h,
            text: p.text,
            bg: p.bg,
            imgData: p.imgData,
            x: p.mesh.position.x,
            y: p.mesh.position.y,
            z: p.mesh.position.z
        }))
    });
}

function restorePlanSnapshot(jsonStr) {
    isRestoringHistory = true;
    try {
        const data = JSON.parse(jsonStr);
        clearAllFurniture();
        clearAllPosters();
        (data.furniture || []).forEach(f => addFurnitureItem(f.type, { ...f, silent: true }));
        (data.posters || []).forEach(p => addPoster({ ...p, silent: true }));
        clearSelection();
    } finally {
        isRestoringHistory = false;
    }
}

function pushHistory() {
    if (isRestoringHistory) return;
    const snap = capturePlanSnapshot();
    if (undoStack.length > 0 && undoStack[undoStack.length - 1] === snap) return;
    undoStack.push(snap);
    if (undoStack.length > MAX_HISTORY) undoStack.shift();
    redoStack = [];
    updateHistoryButtons();
}

function undo() {
    if (undoStack.length <= 1) return;
    const current = undoStack.pop();
    redoStack.push(current);
    const prev = undoStack[undoStack.length - 1];
    restorePlanSnapshot(prev);
    updateHistoryButtons();
    showToast('Rückgängig gemacht');
}

function redo() {
    if (redoStack.length === 0) return;
    const next = redoStack.pop();
    undoStack.push(next);
    restorePlanSnapshot(next);
    updateHistoryButtons();
    showToast('Wiederhergestellt');
}

function updateHistoryButtons() {
    const uBtn = document.getElementById('btn-undo');
    const rBtn = document.getElementById('btn-redo');
    if (uBtn) uBtn.disabled = undoStack.length <= 1;
    if (rBtn) rBtn.disabled = redoStack.length === 0;
}

/* ============================================================================
   SITZORDNUNGS-VORLAGEN (6 PRESETS)
   ============================================================================ */
function applyLayoutPreset(preset) {
    const savedNames = furnitureItems.filter(i => i.type === 'student_chair').map(i => i.studentName);
    const desks = furnitureItems.filter(i => i.type === 'student_desk');
    const chairs = furnitureItems.filter(i => i.type === 'student_chair');

    while (desks.length < 30) desks.push(addFurnitureItem('student_desk', { silent: true }));
    while (chairs.length < 30) chairs.push(addFurnitureItem('student_chair', { silent: true }));

    if (preset === 'standard') {
        const colXs = [-2.25, -0.10, 2.05];
        const rowZs = [-2.20, -0.80, 0.60, 2.00, 3.40];
        let idx = 0;
        colXs.forEach(cx => rowZs.forEach(rz => [-0.385, 0.385].forEach(dx => {
            desks[idx].mesh.position.set(cx + dx, 0, rz);
            desks[idx].mesh.rotation.y = 0;
            chairs[idx].mesh.position.set(cx + dx, 0, rz + 0.48);
            chairs[idx].mesh.rotation.y = 0;
            idx++;
        })));
    }
    else if (preset === 'groups') {
        const islands = [
            { x: -1.78, z: -1.75 }, { x: 1.78, z: -1.75 },
            { x: -1.78, z: 0.85 },  { x: 1.78, z: 0.85 },
            { x: 0.0,   z: 3.45 }
        ];
        let idx = 0;
        islands.forEach(isl => {
            for (let side = 0; side < 2; side++) {
                const sz = side === 0 ? -0.335 : 0.335;
                const rot = side === 0 ? Math.PI : 0;
                const cz = side === 0 ? -0.84 : 0.84;
                [-0.77, 0, 0.77].forEach(dx => {
                    desks[idx].mesh.position.set(isl.x + dx, 0, isl.z + sz);
                    desks[idx].mesh.rotation.y = rot;
                    chairs[idx].mesh.position.set(isl.x + dx, 0, isl.z + cz);
                    chairs[idx].mesh.rotation.y = rot;
                    idx++;
                });
            }
        });
    }
    else if (preset === 'u_shape') {
        let idx = 0;
        const sideZs = [-2.00, -1.15, -0.30, 0.55, 1.40];
        [-2.65, -1.45].forEach(col => {
            sideZs.forEach(zPos => {
                desks[idx].mesh.position.set(col, 0, zPos);
                desks[idx].mesh.rotation.y = -Math.PI / 2;
                chairs[idx].mesh.position.set(col - 0.50, 0, zPos);
                chairs[idx].mesh.rotation.y = -Math.PI / 2;
                idx++;
            });
        });
        [2.65, 1.45].forEach(col => {
            sideZs.forEach(zPos => {
                desks[idx].mesh.position.set(col, 0, zPos);
                desks[idx].mesh.rotation.y = Math.PI / 2;
                chairs[idx].mesh.position.set(col + 0.50, 0, zPos);
                chairs[idx].mesh.rotation.y = Math.PI / 2;
                idx++;
            });
        });
        const botXs = [-1.64, -0.82, 0.0, 0.82, 1.64];
        [2.45, 3.80].forEach(zPos => {
            botXs.forEach(xPos => {
                desks[idx].mesh.position.set(xPos, 0, zPos);
                desks[idx].mesh.rotation.y = 0;
                chairs[idx].mesh.position.set(xPos, 0, zPos + 0.50);
                chairs[idx].mesh.rotation.y = 0;
                idx++;
            });
        });
    }
    else if (preset === 'exam') {
        let idx = 0;
        for (let c = 0; c < 5; c++) {
            for (let r = 0; r < 6; r++) {
                const x = -2.50 + c * 1.25;
                const z = -2.35 + r * 1.28;
                desks[idx].mesh.position.set(x, 0, z);
                desks[idx].mesh.rotation.y = 0;
                chairs[idx].mesh.position.set(x, 0, z + 0.50);
                chairs[idx].mesh.rotation.y = 0;
                idx++;
            }
        }
    }
    else if (preset === 'circle') {
        for (let i = 0; i < 30; i++) {
            const ang = (i / 30) * Math.PI * 2;
            chairs[i].mesh.position.set(0.10 + Math.cos(ang) * 2.10, 0, 0.45 + Math.sin(ang) * 2.65);
            chairs[i].mesh.rotation.y = -ang + Math.PI / 2;
        }
        let dIdx = 0;
        for (let k = 0; k < 10; k++) {
            desks[dIdx].mesh.position.set(-3.02, 0, -2.65 + k * 0.77);
            desks[dIdx].mesh.rotation.y = -Math.PI / 2;
            dIdx++;
        }
        for (let k = 0; k < 10; k++) {
            desks[dIdx].mesh.position.set(3.22, 0, -2.65 + k * 0.77);
            desks[dIdx].mesh.rotation.y = Math.PI / 2;
            dIdx++;
        }
        [3.85, 4.55].forEach(zRow => {
            [-1.56, -0.78, 0.0, 0.78, 1.56].forEach(xPos => {
                desks[dIdx].mesh.position.set(xPos, 0, zRow);
                desks[dIdx].mesh.rotation.y = 0;
                dIdx++;
            });
        });
    }
    else if (preset === 'stations') {
        const stations = [
            { x: -1.78, z: -1.75 }, { x: 1.78, z: -1.75 },
            { x: -1.78, z: 0.85 },  { x: 1.78, z: 0.85 },
            { x: -1.78, z: 3.45 },  { x: 1.78, z: 3.45 }
        ];
        let idx = 0;
        stations.forEach(st => {
            [-0.77, 0.0, 0.77].forEach(dx => {
                desks[idx].mesh.position.set(st.x + dx, 0, st.z - 0.335);
                desks[idx].mesh.rotation.y = Math.PI;
                chairs[idx].mesh.position.set(st.x + dx, 0, st.z - 0.84);
                chairs[idx].mesh.rotation.y = Math.PI;
                idx++;
            });
            [-0.385, 0.385].forEach(dx => {
                desks[idx].mesh.position.set(st.x + dx, 0, st.z + 0.335);
                desks[idx].mesh.rotation.y = 0;
                chairs[idx].mesh.position.set(st.x + dx, 0, st.z + 0.84);
                chairs[idx].mesh.rotation.y = 0;
                idx++;
            });
        });
    }

    chairs.forEach((ch, i) => { if (savedNames[i]) ch.studentName = savedNames[i]; });
    clearSelection();
    pushHistory();
    showToast('Sitzordnungs-Vorlage angewendet');
}

/* ============================================================================
   AUTOMATISCHES WAND-AUSBLENDEN (INKL. NISCHE & FENSTERBANK)
   ============================================================================ */
function updateWallCutaway() {
    if (!wallGroups.front) return;
    const p = camera.position;
    const hideBack = p.z > HALF_D - 0.05;
    const hideFront = p.z < -HALF_D + 0.05;
    const hideLeft = p.x < -HALF_W + 0.05;
    const hideRight = p.x > HALF_W + 0.45;

    wallGroups.back.visible = !hideBack;
    wallGroups.front.visible = !hideFront;
    wallGroups.left.visible = !hideLeft;
    wallGroups.right.visible = !hideRight;

    for (const poster of posterItems) {
        if (poster.wall === 'floor') poster.mesh.visible = true;
        else if (poster.wall === 'front') poster.mesh.visible = !hideFront;
        else if (poster.wall === 'back') poster.mesh.visible = !hideBack;
        else poster.mesh.visible = !hideRight;
    }

    for (const item of furnitureItems) {
        const inRightRecess = item.mesh.position.x > HALF_W - 0.15;
        const onWindowSill = item.mesh.position.x <= SILL_INNER_X + 0.05 && item.mesh.position.y >= SILL_TOP_Y - 0.05;
        item.mesh.visible = !((hideRight && inRightRecess) || (hideLeft && onWindowSill));
    }
}

/* ============================================================================
   FLIMMERFREIE SCHÜLERNAMEN & MASSBAND-LABELS
   ============================================================================ */
function projectToScreen(worldPos) {
    const w = renderer.domElement.clientWidth;
    const h = renderer.domElement.clientHeight;
    tempProjVec.copy(worldPos).project(camera);
    if (tempProjVec.z > 1 || tempProjVec.z < -1) return null;
    return {
        x: (tempProjVec.x * 0.5 + 0.5) * w,
        y: (-tempProjVec.y * 0.5 + 0.5) * h
    };
}

function updateNameLabels() {
    const layer = document.getElementById('name-labels-layer');
    if (!layer) return;

    const activeIds = new Set();
    if (showNames) {
        for (const item of furnitureItems) {
            if (!item.studentName || !item.mesh.visible) continue;
            activeIds.add(item.id);
            let el = labelDOMMap.get(item.id);
            if (!el) {
                el = document.createElement('div');
                el.className = 'student-label';
                layer.appendChild(el);
                labelDOMMap.set(item.id, el);
            }
            if (el.textContent !== item.studentName) el.textContent = item.studentName;

            const pos = item.mesh.position.clone();
            pos.y += 1.02;
            const pt = projectToScreen(pos);
            if (!pt) {
                el.style.opacity = '0';
            } else {
                el.style.opacity = '1';
                el.style.transform = `translate3d(${pt.x.toFixed(1)}px, ${pt.y.toFixed(1)}px, 0) translate(-50%, -100%)`;
            }
        }
    }

    labelDOMMap.forEach((el, id) => {
        if (!activeIds.has(id)) {
            el.remove();
            labelDOMMap.delete(id);
        }
    });
}

function updateMeasureLabels() {
    for (const m of measurements) {
        const mid = new THREE.Vector3().addVectors(m.p1, m.p2).multiplyScalar(0.5);
        mid.y += 0.08;
        const pt = projectToScreen(mid);
        if (!pt) {
            m.labelEl.style.opacity = '0';
        } else {
            m.labelEl.style.opacity = '1';
            m.labelEl.style.transform = `translate3d(${pt.x.toFixed(1)}px, ${pt.y.toFixed(1)}px, 0) translate(-50%, -100%)`;
        }
    }
    if (measurePreviewLabel && measureStartPoint && measurePreviewLine && measurePreviewLine.visible) {
        const posAttr = measurePreviewLine.geometry.attributes.position;
        const p2 = new THREE.Vector3(posAttr.getX(1), posAttr.getY(1), posAttr.getZ(1));
        const mid = new THREE.Vector3().addVectors(measureStartPoint, p2).multiplyScalar(0.5);
        mid.y += 0.08;
        const pt = projectToScreen(mid);
        if (!pt) {
            measurePreviewLabel.style.opacity = '0';
        } else {
            measurePreviewLabel.style.opacity = '1';
            measurePreviewLabel.style.transform = `translate3d(${pt.x.toFixed(1)}px, ${pt.y.toFixed(1)}px, 0) translate(-50%, -100%)`;
        }
    }
}

/* ============================================================================
   MASSBAND-TOOL (TASTE M) — ABSTÄNDE & GANGBREITEN NACHMESSEN
   ============================================================================ */
function toggleMeasureMode(forceVal = null) {
    measureMode = forceVal !== null ? forceVal : !measureMode;
    const btn = document.getElementById('btn-measure-toggle');
    const banner = document.getElementById('measure-banner');
    const text = document.getElementById('measure-banner-text');

    if (measureMode) {
        clearSelection();
        btn.className = 'px-2.5 py-1.5 text-xs font-semibold rounded-xl bg-orange-600 text-white shadow-sm transition flex items-center gap-1';
        banner.classList.remove('hidden');
        text.textContent = 'Maßband aktiv: Startpunkt anklicken';
        renderer.domElement.style.cursor = 'crosshair';
        showToast('Maßband aktiv: 2 Punkte im Raum anklicken');
    } else {
        cancelActiveMeasure();
        btn.className = 'px-2.5 py-1.5 text-xs font-semibold rounded-xl bg-slate-100 hover:bg-orange-50 hover:text-orange-700 text-slate-700 transition flex items-center gap-1';
        banner.classList.add('hidden');
        renderer.domElement.style.cursor = '';
    }
}

function cancelActiveMeasure() {
    measureStartPoint = null;
    if (measurePreviewLine) {
        measureGroup.remove(measurePreviewLine);
        measurePreviewLine = null;
    }
    if (measurePreviewDot) {
        measureGroup.remove(measurePreviewDot);
        measurePreviewDot = null;
    }
    if (measurePreviewLabel) {
        measurePreviewLabel.remove();
        measurePreviewLabel = null;
    }
}

function formatDistance(meters) {
    const cm = Math.round(meters * 100);
    if (meters >= 1.0) {
        return `${meters.toFixed(2).replace('.', ',')} m (${cm} cm)`;
    }
    return `${cm} cm`;
}

function addMeasurementSegment(p1, p2) {
    const dist = p1.distanceTo(p2);
    if (dist < 0.01) return;

    const grp = new THREE.Group();
    const lineMat = new THREE.LineBasicMaterial({ color: 0xea580c, depthTest: false });
    const lineGeo = new THREE.BufferGeometry().setFromPoints([p1, p2]);
    const line = new THREE.Line(lineGeo, lineMat);
    line.renderOrder = 999;

    const dotGeo = new THREE.SphereGeometry(0.032, 14, 14);
    const dotMat = new THREE.MeshBasicMaterial({ color: 0xea580c, depthTest: false });
    const d1 = new THREE.Mesh(dotGeo, dotMat); d1.position.copy(p1); d1.renderOrder = 999;
    const d2 = new THREE.Mesh(dotGeo, dotMat); d2.position.copy(p2); d2.renderOrder = 999;

    grp.add(line, d1, d2);
    measureGroup.add(grp);

    const layer = document.getElementById('measure-labels-layer');
    const lbl = document.createElement('div');
    lbl.className = 'measure-label';
    lbl.textContent = formatDistance(dist);
    layer.appendChild(lbl);

    measurements.push({ p1: p1.clone(), p2: p2.clone(), group: grp, labelEl: lbl });
    showToast(`Gemessen: ${formatDistance(dist)}`);
}

function clearAllMeasurements() {
    cancelActiveMeasure();
    measurements.forEach(m => {
        measureGroup.remove(m.group);
        m.labelEl.remove();
    });
    measurements = [];
    showToast('Alle Messlinien entfernt');
}

function getMeasureHitPoint(clientX, clientY) {
    setPointerNDC(clientX, clientY);
    raycaster.setFromCamera(pointerNDC, camera);
    const hits = raycaster.intersectObjects([furnitureGroup, roomGroup], true);
    for (const h of hits) {
        if (!isObjectVisibleInTree(h.object)) continue;
        const p = h.point.clone();
        if (gridSnap > 0) {
            p.x = Math.round(p.x / gridSnap) * gridSnap;
            p.z = Math.round(p.z / gridSnap) * gridSnap;
        }
        p.y += 0.012;
        return p;
    }
    const pFloor = new THREE.Vector3();
    if (raycaster.ray.intersectPlane(dragPlane, pFloor)) {
        if (gridSnap > 0) {
            pFloor.x = Math.round(pFloor.x / gridSnap) * gridSnap;
            pFloor.z = Math.round(pFloor.z / gridSnap) * gridSnap;
        }
        pFloor.y = 0.012;
        return pFloor;
    }
    return null;
}

function isObjectVisibleInTree(obj) {
    let cur = obj;
    while (cur) {
        if (!cur.visible) return false;
        cur = cur.parent;
    }
    return true;
}

/* ============================================================================
   AUSWAHL, MEHRFACHAUSWAHL, INSPEKTOR & DRAGGING + SNAPPING
   ============================================================================ */
function updateSelectionHighlights() {
    selectionBoxes.forEach(b => scene.remove(b));
    selectionBoxes = [];

    selectedItems.forEach(item => {
        const helper = new THREE.BoxHelper(item.mesh, 0x2563eb);
        scene.add(helper);
        selectionBoxes.push(helper);
    });
    if (selectedPoster) {
        const helper = new THREE.BoxHelper(selectedPoster.mesh, 0x2563eb);
        scene.add(helper);
        selectionBoxes.push(helper);
    }
    updateInspectorUI();
}

function selectSingleItem(item) {
    selectedPoster = null;
    selectedItems = item ? [item] : [];
    updateSelectionHighlights();
}

function toggleMultiSelectItem(item) {
    selectedPoster = null;
    const idx = selectedItems.indexOf(item);
    if (idx >= 0) selectedItems.splice(idx, 1);
    else selectedItems.push(item);
    updateSelectionHighlights();
}

function clearSelection() {
    selectedItems = [];
    selectedPoster = null;
    updateSelectionHighlights();
}

function updateInspectorUI() {
    const panel = document.getElementById('inspector-panel');
    if (selectedItems.length === 0 && !selectedPoster) {
        panel.classList.add('hidden');
        return;
    }
    panel.classList.remove('hidden');

    const posInfo = document.getElementById('insp-pos-info');
    const rotSec = document.getElementById('insp-rot-section');
    const hSec = document.getElementById('insp-height-section');
    const scSec = document.getElementById('insp-scale-section');
    const distSec = document.getElementById('insp-distribute-section');
    const nameSec = document.getElementById('insp-name-section');
    const colSec = document.getElementById('insp-color-section');
    const posSec = document.getElementById('insp-poster-section');
    const dupBtn = document.getElementById('insp-dup-btn');

    if (selectedPoster) {
        document.getElementById('insp-title').textContent = `Plakat: ${selectedPoster.text || 'Bild'}`;
        posInfo.classList.add('hidden');
        rotSec.classList.remove('hidden');
        hSec.classList.add('hidden');
        scSec.classList.add('hidden');
        distSec.classList.add('hidden');
        nameSec.classList.add('hidden');
        colSec.classList.add('hidden');
        posSec.classList.remove('hidden');
        dupBtn.classList.add('hidden');
        const pDeg = Math.round(selectedPoster.rotDeg || 0);
        const normDeg = ((pDeg + 180) % 360 + 360) % 360 - 180;
        document.getElementById('insp-rot-slider').value = normDeg;
        document.getElementById('insp-rot-val').textContent = `${normDeg}°`;
        document.getElementById('insp-poster-shape').value = selectedPoster.shape || 'rect';
        document.getElementById('insp-poster-w').value = Math.round(selectedPoster.w * 100);
        document.getElementById('insp-poster-h').value = Math.round(selectedPoster.h * 100);
        return;
    }

    posSec.classList.add('hidden');
    posInfo.classList.remove('hidden');
    dupBtn.classList.remove('hidden');
    rotSec.classList.remove('hidden');

    const first = selectedItems[0];
    const meta = FURNITURE_META[first.type] || {};
    document.getElementById('insp-title').textContent =
        selectedItems.length > 1 ? `${selectedItems.length} Objekte ausgewählt` : (meta.label || 'Objekt');

    document.getElementById('insp-pos-val').textContent =
        `${first.mesh.position.x.toFixed(2).replace('.', ',')} · ${first.mesh.position.z.toFixed(2).replace('.', ',')} m`;

    const deg = Math.round(THREE.MathUtils.radToDeg(first.mesh.rotation.y)) % 360;
    document.getElementById('insp-rot-slider').value = deg > 180 ? deg - 360 : (deg < -180 ? deg + 360 : deg);
    document.getElementById('insp-rot-val').textContent = `${deg}°`;

    const anyPlaceable = selectedItems.some(it => FURNITURE_META[it.type]?.placeable);
    hSec.classList.toggle('hidden', !anyPlaceable);
    if (anyPlaceable) {
        const cm = Math.round(first.mesh.position.y * 100);
        document.getElementById('insp-height-slider').value = cm;
        document.getElementById('insp-height-val').textContent = `${cm} cm`;
    }

    const anyScalable = selectedItems.some(it => FURNITURE_META[it.type]?.scalable);
    scSec.classList.toggle('hidden', !anyScalable);
    if (anyScalable) {
        const pct = Math.round((first.scale || 1) * 100);
        document.getElementById('insp-scale-slider').value = pct;
        document.getElementById('insp-scale-val').textContent = `${pct}%`;
    }

    const isSingleDevice = selectedItems.length === 1 && FURNITURE_META[first.type]?.isDevice;
    distSec.classList.toggle('hidden', !isSingleDevice);

    const isSingleChair = selectedItems.length === 1 && FURNITURE_META[first.type]?.isChair;
    nameSec.classList.toggle('hidden', !isSingleChair);
    if (isSingleChair) {
        document.getElementById('insp-student-name').value = first.studentName || '';
    }

    const anyColorable = selectedItems.some(it => FURNITURE_META[it.type]?.colorable);
    colSec.classList.toggle('hidden', !anyColorable);
    if (anyColorable) {
        document.getElementById('insp-color-picker').value = first.color || '#1d4ed8';
    }
}

function detectSurfaceHeightAt(x, z, ignoreItems, currentY = 0) {
    // 1) Linke Fensterbank
    if (x <= SILL_INNER_X + 0.04) {
        return SILL_TOP_Y;
    }
    // 2) Eingebaute rechte Holzregale (z = -2.45 bis +2.40): auf das nächstgelegene Regalfach einrasten
    if (x >= HALF_W - 0.08 && z >= -2.45 && z <= 2.40) {
        let bestTier = SHELF_TIERS[0];
        let bestDiff = Infinity;
        for (const ty of SHELF_TIERS) {
            const diff = Math.abs(currentY - ty);
            if (diff < bestDiff) {
                bestDiff = diff;
                bestTier = ty;
            }
        }
        return bestTier;
    }
    // 3) Tische & Rollwagen im Raum
    let bestY = 0;
    for (const other of furnitureItems) {
        if (ignoreItems.includes(other)) continue;
        const topH = FURNITURE_META[other.type]?.surfaceTop;
        if (!topH) continue;
        const box = new THREE.Box3().setFromObject(other.mesh);
        if (x >= box.min.x - 0.04 && x <= box.max.x + 0.04 && z >= box.min.z - 0.04 && z <= box.max.z + 0.04) {
            if (topH > bestY) bestY = topH;
        }
    }
    return bestY;
}

/** Alignment snapping guides: gently snap to nearby furniture X/Z lines when gridSnap is active */
function snapWithAlignment(x, z, ignoreItems) {
    let sx = x;
    let sz = z;
    let showGuideX = false;
    let showGuideZ = false;

    if (gridSnap > 0) {
        sx = Math.round(sx / gridSnap) * gridSnap;
        sz = Math.round(sz / gridSnap) * gridSnap;
        // Also check alignment to nearby items within 0.06m
        let bestDx = 0.055;
        let bestDz = 0.055;
        for (const other of furnitureItems) {
            if (ignoreItems.includes(other)) continue;
            const dx = Math.abs(other.mesh.position.x - x);
            const dz = Math.abs(other.mesh.position.z - z);
            if (dx < bestDx) {
                bestDx = dx;
                sx = other.mesh.position.x;
                showGuideZ = true;
            }
            if (dz < bestDz) {
                bestDz = dz;
                sz = other.mesh.position.z;
                showGuideX = true;
            }
        }
    }

    if (alignGuideZ) {
        alignGuideZ.visible = showGuideZ;
        if (showGuideZ) alignGuideZ.position.x = sx;
    }
    if (alignGuideX) {
        alignGuideX.visible = showGuideX;
        if (showGuideX) alignGuideX.position.z = sz;
    }
    return { x: sx, z: sz };
}

function hideAlignmentGuides() {
    if (alignGuideX) alignGuideX.visible = false;
    if (alignGuideZ) alignGuideZ.visible = false;
}

/* ============================================================================
   INSPEKTOR-AKTIONEN
   ============================================================================ */
function applyPosterRotation(poster) {
    const rad = THREE.MathUtils.degToRad(poster.rotDeg || 0);
    poster.mesh.rotation.order = 'YXZ';
    if (poster.wall === 'floor') {
        poster.mesh.rotation.set(-Math.PI / 2, rad, 0);
    } else if (poster.wall === 'front') {
        poster.mesh.rotation.set(0, 0, rad);
    } else if (poster.wall === 'back') {
        poster.mesh.rotation.set(0, Math.PI, rad);
    } else {
        poster.mesh.rotation.set(0, -Math.PI / 2, rad);
    }
}

function rotateSelected(deltaDeg) {
    if (selectedPoster) {
        selectedPoster.rotDeg = (((selectedPoster.rotDeg || 0) + deltaDeg + 180) % 360 + 360) % 360 - 180;
        applyPosterRotation(selectedPoster);
        updateSelectionHighlights();
        pushHistory();
        return;
    }
    if (selectedItems.length === 0) return;
    const rad = THREE.MathUtils.degToRad(deltaDeg);
    selectedItems.forEach(item => { item.mesh.rotation.y += rad; });
    updateSelectionHighlights();
    pushHistory();
}

function setSelectedRotation(deg, save = false) {
    if (selectedPoster) {
        selectedPoster.rotDeg = deg;
        applyPosterRotation(selectedPoster);
        document.getElementById('insp-rot-val').textContent = `${deg}°`;
        selectionBoxes.forEach(b => b.update());
        if (save) pushHistory();
        return;
    }
    if (selectedItems.length === 0) return;
    const rad = THREE.MathUtils.degToRad(deg);
    selectedItems.forEach(item => { item.mesh.rotation.y = rad; });
    document.getElementById('insp-rot-val').textContent = `${deg}°`;
    selectionBoxes.forEach(b => b.update());
    if (save) pushHistory();
}

function setSelectedHeight(yMeters, save = false) {
    selectedItems.forEach(item => {
        if (FURNITURE_META[item.type]?.placeable) {
            item.mesh.position.y = yMeters;
        }
    });
    const cm = Math.round(yMeters * 100);
    document.getElementById('insp-height-slider').value = cm;
    document.getElementById('insp-height-val').textContent = `${cm} cm`;
    selectionBoxes.forEach(b => b.update());
    if (save) pushHistory();
}

function setSelectedScale(scaleVal, save = false) {
    selectedItems.forEach(item => {
        if (FURNITURE_META[item.type]?.scalable) {
            item.scale = scaleVal;
            item.mesh.scale.setScalar(scaleVal);
        }
    });
    document.getElementById('insp-scale-val').textContent = `${Math.round(scaleVal * 100)}%`;
    selectionBoxes.forEach(b => b.update());
    if (save) pushHistory();
}

function setSelectedColor(hex, save = true) {
    selectedItems.forEach(item => {
        if (!FURNITURE_META[item.type]?.colorable) return;
        item.color = hex;
        (item.mesh.userData.colorMaterials || []).forEach(m => m.color.set(hex));
    });
    document.getElementById('insp-color-picker').value = hex;
    if (save) pushHistory();
}

function recolorCategory(hex) {
    const sel = document.getElementById('global-color-target');
    const target = sel ? sel.value : 'chairs';
    const picker = document.getElementById('global-color-picker');
    if (picker) picker.value = hex;

    const categoryMap = {
        chairs:  ['student_chair', 'teacher_chair'],
        stool:   ['stool'],
        beanbag: ['beanbag'],
        rug:     ['rug'],
        divider: ['divider'],
        plants:  ['plant_large', 'plant_small'],
        laptop:  ['laptop'],
        ipad:    ['ipad'],
        bins:    ['bin_paper', 'bin_residual'],
        storage: ['folder_set', 'book_stack', 'storage_box']
    };

    let count = 0;
    furnitureItems.forEach(item => {
        if (!FURNITURE_META[item.type]?.colorable) return;
        const matches = target === 'all' || (categoryMap[target] && categoryMap[target].includes(item.type));
        if (matches) {
            item.color = hex;
            (item.mesh.userData.colorMaterials || []).forEach(mat => mat.color.set(hex));
            count++;
        }
    });

    if (count > 0) pushHistory();
    const label = sel ? sel.options[sel.selectedIndex].text : 'Objekte';
    showToast(count > 0 ? `${label} neu eingefärbt` : 'Keine passenden Objekte im Raum');
}

function distributeSelectedDeviceToDesks() {
    if (selectedItems.length !== 1) return;
    const src = selectedItems[0];
    if (!FURNITURE_META[src.type]?.isDevice) return;

    const desks = furnitureItems.filter(i => i.type === 'student_desk');
    let added = 0;
    desks.forEach(desk => {
        const dx = desk.mesh.position.x;
        const dz = desk.mesh.position.z;
        const hasDevice = furnitureItems.some(it =>
            FURNITURE_META[it.type]?.isDevice &&
            Math.hypot(it.mesh.position.x - dx, it.mesh.position.z - dz) < 0.35
        );
        if (!hasDevice) {
            addFurnitureItem(src.type, {
                x: dx, y: 0.74, z: dz,
                rotY: desk.mesh.rotation.y,
                color: src.color,
                silent: true
            });
            added++;
        }
    });
    if (added > 0) pushHistory();
    showToast(added > 0 ? `${added}× ${FURNITURE_META[src.type].label} auf freien Tischen verteilt` : 'Alle Tische haben bereits ein Gerät');
}

function duplicateSelected() {
    if (selectedItems.length === 0) return;
    const clones = [];
    selectedItems.forEach(it => {
        const copy = addFurnitureItem(it.type, {
            x: Math.min(HALF_W - 0.4, it.mesh.position.x + 0.45),
            y: it.mesh.position.y,
            z: Math.min(HALF_D - 0.4, it.mesh.position.z + 0.45),
            rotY: it.mesh.rotation.y,
            color: it.color,
            scale: it.scale,
            silent: true
        });
        if (copy) clones.push(copy);
    });
    selectedItems = clones;
    updateSelectionHighlights();
    pushHistory();
    showToast(`${clones.length} Objekt(e) dupliziert`);
}

function deleteSelected() {
    if (selectedPoster) {
        postersGroup.remove(selectedPoster.mesh);
        posterItems = posterItems.filter(p => p !== selectedPoster);
        selectedPoster = null;
        renderPosterList();
        updateSelectionHighlights();
        pushHistory();
        showToast('Plakat entfernt');
        return;
    }
    if (selectedItems.length === 0) return;
    const n = selectedItems.length;
    selectedItems.forEach(it => {
        furnitureGroup.remove(it.mesh);
        const el = labelDOMMap.get(it.id);
        if (el) { el.remove(); labelDOMMap.delete(it.id); }
    });
    furnitureItems = furnitureItems.filter(it => !selectedItems.includes(it));
    selectedItems = [];
    updateSelectionHighlights();
    pushHistory();
    showToast(`${n} Objekt(e) entfernt`);
}

/* ============================================================================
   PLAKATE & EIGENE BILDER (WAND + BODEN, DREHBAR, VERSCHIEDENE FORMEN)
   ============================================================================ */
function tracePosterShapePath(ctx, w, h, shape, pad = 10) {
    const x0 = pad, y0 = pad, x1 = w - pad, y1 = h - pad;
    const rw = x1 - x0, rh = y1 - y0;
    const cx = w / 2, cy = h / 2;

    ctx.beginPath();
    if (shape === 'rounded') {
        const r = Math.min(rw, rh) * 0.16;
        ctx.moveTo(x0 + r, y0);
        ctx.lineTo(x1 - r, y0);
        ctx.quadraticCurveTo(x1, y0, x1, y0 + r);
        ctx.lineTo(x1, y1 - r);
        ctx.quadraticCurveTo(x1, y1, x1 - r, y1);
        ctx.lineTo(x0 + r, y1);
        ctx.quadraticCurveTo(x0, y1, x0, y1 - r);
        ctx.lineTo(x0, y0 + r);
        ctx.quadraticCurveTo(x0, y0, x0 + r, y0);
        ctx.closePath();
    } else if (shape === 'circle') {
        ctx.ellipse(cx, cy, rw / 2, rh / 2, 0, 0, Math.PI * 2);
        ctx.closePath();
    } else if (shape === 'triangle') {
        ctx.moveTo(cx, y0);
        ctx.lineTo(x1, y1);
        ctx.lineTo(x0, y1);
        ctx.closePath();
    } else if (shape === 'star') {
        const spikes = 5;
        const rxOut = rw / 2, ryOut = rh / 2;
        const rxIn = rxOut * 0.44, ryIn = ryOut * 0.44;
        for (let i = 0; i < spikes * 2; i++) {
            const ang = (i * Math.PI) / spikes - Math.PI / 2;
            const rx = i % 2 === 0 ? rxOut : rxIn;
            const ry = i % 2 === 0 ? ryOut : ryIn;
            const px = cx + Math.cos(ang) * rx;
            const py = cy + Math.sin(ang) * ry;
            if (i === 0) ctx.moveTo(px, py);
            else ctx.lineTo(px, py);
        }
        ctx.closePath();
    } else if (shape === 'arrow') {
        const shaftH = rh * 0.44;
        const headX = x0 + rw * 0.58;
        ctx.moveTo(x0, cy - shaftH / 2);
        ctx.lineTo(headX, cy - shaftH / 2);
        ctx.lineTo(headX, y0);
        ctx.lineTo(x1, cy);
        ctx.lineTo(headX, y1);
        ctx.lineTo(headX, cy + shaftH / 2);
        ctx.lineTo(x0, cy + shaftH / 2);
        ctx.closePath();
    } else if (shape === 'hexagon') {
        const rx = rw / 2, ry = rh / 2;
        for (let i = 0; i < 6; i++) {
            const ang = (i * Math.PI) / 3 - Math.PI / 2;
            const px = cx + Math.cos(ang) * rx;
            const py = cy + Math.sin(ang) * ry;
            if (i === 0) ctx.moveTo(px, py);
            else ctx.lineTo(px, py);
        }
        ctx.closePath();
    } else {
        ctx.rect(x0, y0, rw, rh);
    }
}

function buildPosterTexture(opts) {
    const c = document.createElement('canvas');
    c.width = 512;
    c.height = Math.max(128, Math.round(512 * (opts.h / opts.w)));
    const ctx = c.getContext('2d');
    const shape = opts.shape || 'rect';
    const tex = new THREE.CanvasTexture(c);
    tex.colorSpace = THREE.SRGBColorSpace;

    const renderContent = (img = null) => {
        ctx.clearRect(0, 0, c.width, c.height);
        ctx.save();
        tracePosterShapePath(ctx, c.width, c.height, shape, 10);
        ctx.clip();

        ctx.fillStyle = opts.bg || '#fef3c7';
        ctx.fillRect(0, 0, c.width, c.height);

        if (img) {
            ctx.drawImage(img, 0, 0, c.width, c.height);
        }

        if (opts.text) {
            ctx.fillStyle = '#0f172a';
            const fontSize = Math.max(24, Math.min(44, Math.round(Math.min(c.width, c.height) * 0.13)));
            ctx.font = `bold ${fontSize}px Inter, sans-serif`;
            ctx.textAlign = 'center';
            ctx.textBaseline = 'middle';
            const textY = shape === 'triangle'
                ? c.height * 0.68
                : (img ? c.height * 0.80 : c.height / 2);
            ctx.fillText(opts.text, c.width / 2, textY, c.width * 0.78);
        }
        ctx.restore();

        // Sauberer Rahmen entlang der gewählten Form
        ctx.save();
        tracePosterShapePath(ctx, c.width, c.height, shape, 10);
        ctx.strokeStyle = '#64748b';
        ctx.lineWidth = 10;
        ctx.lineJoin = 'round';
        ctx.stroke();
        ctx.restore();
        tex.needsUpdate = true;
    };

    if (opts.imgData) {
        const img = new Image();
        img.onload = () => renderContent(img);
        img.src = opts.imgData;
    } else {
        renderContent(null);
    }
    return tex;
}

function createPosterFromUI() {
    const wall = document.getElementById('poster-wall').value;
    const shape = document.getElementById('poster-shape').value || 'rect';
    const w = Math.max(0.15, Number(document.getElementById('poster-w').value || 60) / 100);
    const h = Math.max(0.15, Number(document.getElementById('poster-h').value || 85) / 100);
    const text = document.getElementById('poster-text').value.trim();
    const bg = document.getElementById('poster-bg').value;
    addPoster({ wall, shape, rotDeg: 0, w, h, text, bg, imgData: pendingPosterImageData });
    pendingPosterImageData = null;
    document.getElementById('poster-file').value = '';
}

function addPoster(opts) {
    const shape = opts.shape || 'rect';
    const tex = buildPosterTexture({ ...opts, shape });

    const mesh = new THREE.Mesh(
        new THREE.PlaneGeometry(opts.w, opts.h),
        new THREE.MeshStandardMaterial({
            map: tex,
            transparent: true,
            alphaTest: 0.45,
            roughness: 0.58,
            side: THREE.DoubleSide
        })
    );
    mesh.receiveShadow = (opts.wall === 'floor');

    if (opts.wall === 'floor') {
        mesh.position.set(opts.x ?? 0.0, 0.008, opts.z ?? -3.2);
    } else if (opts.wall === 'front') {
        mesh.position.set(opts.x ?? -1.5, opts.y ?? 1.65, -HALF_D + 0.032);
    } else if (opts.wall === 'back') {
        mesh.position.set(opts.x ?? 1.2, opts.y ?? 1.65, HALF_D - 0.032);
    } else {
        mesh.position.set(HALF_W - 0.042, opts.y ?? 1.45, opts.z ?? -0.62);
    }

    const poster = {
        id: opts.id || ('poster_' + Math.random().toString(36).slice(2, 8)),
        wall: opts.wall,
        shape,
        rotDeg: opts.rotDeg || 0,
        w: opts.w,
        h: opts.h,
        text: opts.text || 'Plakat',
        bg: opts.bg,
        imgData: opts.imgData || null,
        mesh
    };
    applyPosterRotation(poster);
    mesh.userData.posterItem = poster;
    postersGroup.add(mesh);
    posterItems.push(poster);
    renderPosterList();
    if (!opts.silent) {
        selectedItems = [];
        selectedPoster = poster;
        updateSelectionHighlights();
        pushHistory();
        showToast(opts.wall === 'floor' ? 'Boden-Plakat aufgeklebt (verschieb- & drehbar)' : 'Plakat aufgehängt (verschieb- & drehbar)');
    }
}

function updateSelectedPosterGeometryOrShape() {
    if (!selectedPoster) return;
    const nw = Math.max(0.15, Number(document.getElementById('insp-poster-w').value) / 100);
    const nh = Math.max(0.15, Number(document.getElementById('insp-poster-h').value) / 100);
    const nShape = document.getElementById('insp-poster-shape').value || 'rect';
    selectedPoster.w = nw;
    selectedPoster.h = nh;
    selectedPoster.shape = nShape;
    selectedPoster.mesh.geometry.dispose();
    selectedPoster.mesh.geometry = new THREE.PlaneGeometry(nw, nh);
    const oldMap = selectedPoster.mesh.material.map;
    selectedPoster.mesh.material.map = buildPosterTexture(selectedPoster);
    selectedPoster.mesh.material.needsUpdate = true;
    if (oldMap) oldMap.dispose();
    updateSelectionHighlights();
    renderPosterList();
    pushHistory();
}

function renderPosterList() {
    const list = document.getElementById('poster-list');
    if (!list) return;
    if (posterItems.length === 0) {
        list.textContent = 'Noch keine Plakate.';
        return;
    }
    list.innerHTML = '';
    posterItems.forEach(p => {
        const row = document.createElement('div');
        row.className = 'flex items-center justify-between px-2 py-1.5 rounded-lg bg-slate-50 border border-slate-200 cursor-pointer hover:bg-blue-50';
        row.innerHTML = `<span class="truncate font-medium text-slate-700">${p.text} (${Math.round(p.w * 100)}×${Math.round(p.h * 100)})</span>`;
        row.onclick = () => { selectedItems = []; selectedPoster = p; updateSelectionHighlights(); };
        list.appendChild(row);
    });
}

/* ============================================================================
   WHITEBOARD-ZEICHENMODUS
   ============================================================================ */
function openBoardEditor(boardId) {
    const b = writableBoards[boardId];
    if (!b) return;
    activeBoardId = boardId;
    document.getElementById('board-modal-title').textContent = b.label;
    const drawC = document.getElementById('board-draw-canvas');
    drawC.width = b.canvas.width;
    drawC.height = b.canvas.height;
    const ctx = drawC.getContext('2d');
    ctx.drawImage(b.canvas, 0, 0);
    document.getElementById('board-modal').classList.remove('hidden');
}

function closeBoardEditor() {
    if (activeBoardId && writableBoards[activeBoardId]) {
        const b = writableBoards[activeBoardId];
        const drawC = document.getElementById('board-draw-canvas');
        b.ctx.clearRect(0, 0, b.canvas.width, b.canvas.height);
        b.ctx.drawImage(drawC, 0, 0);
        b.texture.needsUpdate = true;
    }
    activeBoardId = null;
    document.getElementById('board-modal').classList.add('hidden');
}

function setBoardTool(tool) {
    boardTool = tool;
    document.getElementById('tool-pen').className = tool === 'pen'
        ? 'px-2.5 py-1 text-xs font-semibold rounded-lg bg-blue-600 text-white'
        : 'px-2.5 py-1 text-xs font-semibold rounded-lg bg-white border border-slate-300 text-slate-700';
    document.getElementById('tool-eraser').className = tool === 'eraser'
        ? 'px-2.5 py-1 text-xs font-semibold rounded-lg bg-blue-600 text-white'
        : 'px-2.5 py-1 text-xs font-semibold rounded-lg bg-white border border-slate-300 text-slate-700';
}

function addTextToBoard() {
    const txt = document.getElementById('board-text-input').value.trim();
    if (!txt) return;
    const c = document.getElementById('board-draw-canvas');
    const ctx = c.getContext('2d');
    ctx.fillStyle = document.getElementById('board-pen-color').value;
    ctx.font = 'bold 34px Inter, sans-serif';
    ctx.fillText(txt, 32, 60 + Math.random() * (c.height - 100));
    document.getElementById('board-text-input').value = '';
}

function clearCurrentBoard() {
    const c = document.getElementById('board-draw-canvas');
    const ctx = c.getContext('2d');
    ctx.fillStyle = '#f8fafc';
    ctx.fillRect(0, 0, c.width, c.height);
}

/* ============================================================================
   SITZPLAN-MODAL
   ============================================================================ */
function openSeatingModal() {
    const list = document.getElementById('seating-list');
    list.innerHTML = '';
    const chairs = furnitureItems.filter(i => i.type === 'student_chair');
    chairs.forEach((ch, idx) => {
        const wrap = document.createElement('div');
        wrap.className = 'flex items-center gap-1.5';
        wrap.innerHTML = `<span class="text-[11px] font-semibold text-slate-400 w-6">${idx + 1}.</span>`;
        const inp = document.createElement('input');
        inp.type = 'text';
        inp.value = ch.studentName || '';
        inp.placeholder = `Platz ${idx + 1}`;
        inp.className = 'flex-1 text-xs rounded-lg border border-slate-300 px-2 py-1 focus:outline-none focus:ring-2 focus:ring-blue-500';
        inp.oninput = () => { ch.studentName = inp.value.trim(); };
        inp.onchange = () => pushHistory();
        wrap.appendChild(inp);
        list.appendChild(wrap);
    });
    document.getElementById('seating-modal').classList.remove('hidden');
}

function closeSeatingModal() {
    document.getElementById('seating-modal').classList.add('hidden');
}

function shuffleSeatingNames() {
    const chairs = furnitureItems.filter(i => i.type === 'student_chair');
    const names = chairs.map(c => c.studentName).filter(Boolean);
    for (let i = names.length - 1; i > 0; i--) {
        const j = Math.floor(Math.random() * (i + 1));
        [names[i], names[j]] = [names[j], names[i]];
    }
    chairs.forEach((c, i) => { c.studentName = names[i] || ''; });
    openSeatingModal();
    pushHistory();
    showToast('Sitzplätze zufällig gemischt');
}

function clearAllStudentNames() {
    furnitureItems.forEach(i => { i.studentName = ''; });
    openSeatingModal();
    pushHistory();
    showToast('Alle Schülernamen entfernt');
}

/* ============================================================================
   KAMERA, MODUS, SCREENSHOT, EXPORT & IMPORT
   ============================================================================ */
function setCameraPreset(preset) {
    if (preset === 'bird') {
        camCtrl.setPose(new THREE.Vector3(-0.2, 9.6, 9.6), new THREE.Vector3(0, 0.55, 0.0));
    } else if (preset === 'top') {
        camCtrl.setPose(new THREE.Vector3(0, 14.5, 0.25), new THREE.Vector3(0, 0, 0));
    } else if (preset === 'teacher') {
        camCtrl.setPose(new THREE.Vector3(-2.35, 1.65, -4.35), new THREE.Vector3(0.3, 1.15, 2.5));
    } else if (preset === 'student') {
        camCtrl.setPose(new THREE.Vector3(0.0, 1.45, 4.35), new THREE.Vector3(-0.2, 1.25, -3.5));
    } else if (preset === 'shelves') {
        camCtrl.setPose(new THREE.Vector3(-2.6, 2.2, 0.2), new THREE.Vector3(3.6, 1.35, 0.2));
    }
}

function toggleEditMode() {
    if (measureMode) toggleMeasureMode(false);
    editMode = !editMode;
    camCtrl.enabled = !editMode;
    const btn = document.getElementById('btn-mode-toggle');
    const dot = document.getElementById('mode-dot');
    const lbl = document.getElementById('mode-label');
    if (editMode) {
        btn.className = 'px-2.5 py-1.5 text-[11px] font-semibold rounded-xl flex items-center gap-1.5 transition shadow-sm bg-blue-600 text-white hover:bg-blue-700 whitespace-nowrap shrink-0';
        dot.className = 'w-2 h-2 rounded-full bg-emerald-300 shrink-0';
        lbl.textContent = 'Bearbeiten';
        showToast('Bearbeitungsmodus aktiv (1 Finger bewegt Objekte, 2 Finger zoomen)');
    } else {
        btn.className = 'px-2.5 py-1.5 text-[11px] font-semibold rounded-xl flex items-center gap-1.5 transition shadow-sm bg-slate-800 text-white hover:bg-slate-700 whitespace-nowrap shrink-0';
        dot.className = 'w-2 h-2 rounded-full bg-amber-400 shrink-0';
        lbl.textContent = 'Kamera';
        showToast('Kamera-Modus aktiv (Raum frei drehen)');
    }
}

function toggleMultiSelectMode(forceVal = null) {
    multiSelectMode = forceVal !== null ? forceVal : !multiSelectMode;
    const btn = document.getElementById('btn-multiselect-toggle');
    if (btn) {
        btn.className = multiSelectMode
            ? 'px-2 py-1.5 text-[11px] font-semibold rounded-xl bg-indigo-600 text-white shadow-sm transition flex items-center gap-1 whitespace-nowrap shrink-0'
            : 'px-2 py-1.5 text-[11px] font-semibold rounded-xl bg-slate-100 hover:bg-indigo-50 hover:text-indigo-700 text-slate-700 transition flex items-center gap-1 whitespace-nowrap shrink-0';
    }
    showToast(multiSelectMode ? 'Mehrfachauswahl aktiv: mehrere Objekte antippen' : 'Mehrfachauswahl beendet');
}

function setSidebarOpen(open) {
    const sb = document.getElementById('left-sidebar');
    const bd = document.getElementById('sidebar-backdrop');
    if (!sb) return;
    if (window.innerWidth < 1024) {
        sb.classList.toggle('-translate-x-full', !open);
        sb.classList.toggle('translate-x-0', open);
        if (bd) bd.classList.toggle('hidden', !open);
    } else {
        sb.classList.toggle('hidden', !open);
        setTimeout(onWindowResize, 50);
    }
}

function toggleSidebar() {
    const sb = document.getElementById('left-sidebar');
    if (!sb) return;
    if (window.innerWidth < 1024) {
        const isClosed = sb.classList.contains('-translate-x-full');
        setSidebarOpen(isClosed);
    } else {
        const isHidden = sb.classList.contains('hidden');
        setSidebarOpen(isHidden);
    }
}

function closeDrawerOnTablet() {
    if (window.innerWidth < 1024) setSidebarOpen(false);
}

function takeScreenshot() {
    renderer.render(scene, camera);
    const link = document.createElement('a');
    link.download = 'klassenraum-3d-blender.png';
    link.href = renderer.domElement.toDataURL('image/png');
    link.click();
    showToast('Screenshot gespeichert');
}

function exportPlan() {
    const data = {
        furniture: furnitureItems.map(i => ({
            type: i.type, color: i.color, scale: i.scale, studentName: i.studentName,
            x: i.mesh.position.x, y: i.mesh.position.y, z: i.mesh.position.z, rotY: i.mesh.rotation.y
        })),
        posters: posterItems.map(p => ({
            wall: p.wall, shape: p.shape || 'rect', rotDeg: p.rotDeg || 0,
            w: p.w, h: p.h, text: p.text, bg: p.bg, imgData: p.imgData,
            x: p.mesh.position.x, y: p.mesh.position.y, z: p.mesh.position.z
        })),
        slidingBoards: slidingBoards.map(sb => ({
            isPinboard: sb.isPinboard, slideOffset: sb.slideOffset, removed: !!sb.removed
        }))
    };
    const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = 'klassenraum-plan.json';
    a.click();
    showToast('Raumplan als JSON exportiert');
}

function importPlan(e) {
    const file = e.target.files[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = async () => {
        try {
            const data = JSON.parse(reader.result);
            const neededTypes = [...new Set((data.furniture || []).map(f => f.type))];
            await Promise.all(neededTypes.map(t => loadSingleAsset(t)));
            clearAllFurniture();
            clearAllPosters();
            (data.furniture || []).forEach(f => addFurnitureItem(f.type, { ...f, silent: true }));
            (data.posters || []).forEach(p => addPoster({ ...p, silent: true }));
            if (Array.isArray(data.slidingBoards)) {
                data.slidingBoards.forEach((cfg, idx) => {
                    const sb = slidingBoards[idx];
                    if (!sb) return;
                    sb.isPinboard = !!cfg.isPinboard;
                    sb.surface.material = sb.isPinboard ? sb.pinMat : sb.wbMat;
                    sb.slideOffset = cfg.slideOffset || 0;
                    sb.group.position.z = THREE.MathUtils.clamp(sb.baseZ + sb.slideOffset, -1.90, 1.85);
                    sb.removed = !!cfg.removed;
                    sb.group.visible = !sb.removed;
                });
                buildSlidingBoardControls();
            }
            clearSelection();
            pushHistory();
            showToast('Raumplan erfolgreich geladen');
        } catch (err) {
            console.error(err);
            showToast('Fehler beim Laden der JSON-Datei');
        }
    };
    reader.readAsText(file);
    e.target.value = '';
}

/* ============================================================================
   POINTER & KEYBOARD INTERAKTION IM 3D-VIEWPORT
   ============================================================================ */
function setPointerNDC(clientX, clientY) {
    const rect = renderer.domElement.getBoundingClientRect();
    pointerNDC.x = ((clientX - rect.left) / rect.width) * 2 - 1;
    pointerNDC.y = -((clientY - rect.top) / rect.height) * 2 + 1;
}

function findFurnitureAncestor(obj) {
    let cur = obj;
    while (cur) {
        if (cur.userData && cur.userData.furnitureItem) return cur.userData.furnitureItem;
        cur = cur.parent;
    }
    return null;
}

function bindViewportEvents() {
    const dom = renderer.domElement;

    dom.addEventListener('pointerdown', (e) => {
        if (e.button !== 0 || activeTouchCount >= 2) return;
        pointerDownPos = { x: e.clientX, y: e.clientY };

        // Maßband-Modus hat Vorrang
        if (measureMode) {
            const pt = getMeasureHitPoint(e.clientX, e.clientY);
            if (!pt) return;
            if (!measureStartPoint) {
                measureStartPoint = pt.clone();
                const dotGeo = new THREE.SphereGeometry(0.035, 14, 14);
                const dotMat = new THREE.MeshBasicMaterial({ color: 0xea580c, depthTest: false });
                measurePreviewDot = new THREE.Mesh(dotGeo, dotMat);
                measurePreviewDot.position.copy(pt);
                measurePreviewDot.renderOrder = 999;
                measureGroup.add(measurePreviewDot);

                const lineGeo = new THREE.BufferGeometry().setFromPoints([pt, pt.clone()]);
                const lineMat = new THREE.LineDashedMaterial({ color: 0xf97316, dashSize: 0.08, gapSize: 0.04, depthTest: false });
                measurePreviewLine = new THREE.Line(lineGeo, lineMat);
                measurePreviewLine.renderOrder = 999;
                measureGroup.add(measurePreviewLine);

                measurePreviewLabel = document.createElement('div');
                measurePreviewLabel.className = 'measure-label';
                measurePreviewLabel.textContent = '0 cm';
                document.getElementById('measure-labels-layer').appendChild(measurePreviewLabel);

                document.getElementById('measure-banner-text').textContent = 'Maßband aktiv: Endpunkt anklicken (Esc abbrechen)';
            } else {
                addMeasurementSegment(measureStartPoint, pt);
                cancelActiveMeasure();
                document.getElementById('measure-banner-text').textContent = 'Maßband aktiv: Neuen Startpunkt anklicken';
            }
            return;
        }

        setPointerNDC(e.clientX, e.clientY);
        raycaster.setFromCamera(pointerNDC, camera);

        // 1) Plakate prüfen (nur im Bearbeiten-Modus)
        if (editMode) {
            const pHits = raycaster.intersectObjects(postersGroup.children, false);
            if (pHits.length > 0 && pHits[0].object.visible) {
                const poster = pHits[0].object.userData.posterItem;
                if (poster) {
                    selectedItems = [];
                    selectedPoster = poster;
                    updateSelectionHighlights();
                    isDraggingPoster = true;
                    didMoveDuringDrag = false;
                    return;
                }
            }
        }

        // 2) Möbel prüfen
        const fHits = raycaster.intersectObjects(furnitureGroup.children, true);
        const visibleHit = fHits.find(h => isObjectVisibleInTree(h.object));
        if (visibleHit && editMode) {
            const item = findFurnitureAncestor(visibleHit.object);
            if (item) {
                if (e.shiftKey || multiSelectMode) {
                    toggleMultiSelectItem(item);
                } else if (!selectedItems.includes(item)) {
                    selectSingleItem(item);
                }
                if (selectedItems.length > 0 && raycaster.ray.intersectPlane(dragPlane, dragStartWorld)) {
                    isDraggingItem = true;
                    didMoveDuringDrag = false;
                    dragItemOffsets = selectedItems.map(it => ({
                        item: it,
                        dx: it.mesh.position.x - dragStartWorld.x,
                        dz: it.mesh.position.z - dragStartWorld.z
                    }));
                }
                return;
            }
        }

        // 3) Beschreibbare Whiteboards (Doppelklick oder Klick im Bearbeiten-Modus)
        const bTargets = Object.values(writableBoards)
            .filter(b => isObjectVisibleInTree(b.surface))
            .map(b => b.surface);
        const bHits = raycaster.intersectObjects(bTargets, false);
        if (bHits.length > 0) {
            const now = performance.now();
            const boardId = bHits[0].object.userData.boardId;
            if (editMode || now - lastClickTime < 380) {
                openBoardEditor(boardId);
                lastClickTime = 0;
                return;
            }
            lastClickTime = now;
        }

        if (editMode) {
            clearSelection();
        }
    });

    window.addEventListener('pointermove', (e) => {
        if (measureMode && measureStartPoint && measurePreviewLine) {
            const pt = getMeasureHitPoint(e.clientX, e.clientY);
            if (pt) {
                const pos = measurePreviewLine.geometry.attributes.position;
                pos.setXYZ(1, pt.x, pt.y, pt.z);
                pos.needsUpdate = true;
                measurePreviewLine.computeLineDistances();
                if (measurePreviewLabel) {
                    measurePreviewLabel.textContent = formatDistance(measureStartPoint.distanceTo(pt));
                }
            }
            return;
        }

        if (isDraggingItem && selectedItems.length > 0) {
            setPointerNDC(e.clientX, e.clientY);
            raycaster.setFromCamera(pointerNDC, camera);
            const hit = new THREE.Vector3();
            if (raycaster.ray.intersectPlane(dragPlane, hit)) {
                didMoveDuringDrag = true;
                const isSingle = dragItemOffsets.length === 1;
                dragItemOffsets.forEach(({ item, dx, dz }) => {
                    const meta = FURNITURE_META[item.type] || {};
                    let nx = hit.x + dx;
                    let nz = hit.z + dz;
                    if (isSingle) {
                        const snapped = snapWithAlignment(nx, nz, selectedItems);
                        nx = snapped.x;
                        nz = snapped.z;
                    } else if (gridSnap > 0) {
                        nx = Math.round(nx / gridSnap) * gridSnap;
                        nz = Math.round(nz / gridSnap) * gridSnap;
                    }
                    const minX = meta.placeable ? (-HALF_W + 0.06) : (-HALF_W + 0.25);
                    const inShelfZ = (nz >= -2.45 && nz <= 2.40);
                    const allowRecess = (item.type === 'bin_paper' || item.type === 'bin_residual') || (meta.placeable && inShelfZ);
                    const maxX = allowRecess ? (HALF_W + 0.38) : (HALF_W - 0.25);
                    nx = THREE.MathUtils.clamp(nx, minX, maxX);
                    nz = THREE.MathUtils.clamp(nz, -HALF_D + 0.25, HALF_D - 0.25);

                    item.mesh.position.x = nx;
                    item.mesh.position.z = nz;

                    if (meta.placeable) {
                        const autoY = detectSurfaceHeightAt(nx, nz, selectedItems, item.mesh.position.y);
                        item.mesh.position.y = autoY;
                    }
                });
                selectionBoxes.forEach(b => b.update());
                updateInspectorUI();
            }
        }
        else if (isDraggingPoster && selectedPoster) {
            setPointerNDC(e.clientX, e.clientY);
            raycaster.setFromCamera(pointerNDC, camera);
            didMoveDuringDrag = true;
            if (selectedPoster.wall === 'floor') {
                const floorPlane = new THREE.Plane(new THREE.Vector3(0, 1, 0), -0.008);
                const hit = new THREE.Vector3();
                if (raycaster.ray.intersectPlane(floorPlane, hit)) {
                    let fx = hit.x;
                    let fz = hit.z;
                    if (gridSnap > 0) {
                        fx = Math.round(fx / gridSnap) * gridSnap;
                        fz = Math.round(fz / gridSnap) * gridSnap;
                    }
                    selectedPoster.mesh.position.set(
                        THREE.MathUtils.clamp(fx, -HALF_W + 0.15, HALF_W - 0.15),
                        0.008,
                        THREE.MathUtils.clamp(fz, -HALF_D + 0.15, HALF_D - 0.15)
                    );
                    selectionBoxes.forEach(b => b.update());
                }
            } else {
                let wallPlane;
                if (selectedPoster.wall === 'front') wallPlane = new THREE.Plane(new THREE.Vector3(0, 0, 1), HALF_D - 0.032);
                else if (selectedPoster.wall === 'back') wallPlane = new THREE.Plane(new THREE.Vector3(0, 0, -1), HALF_D - 0.032);
                else wallPlane = new THREE.Plane(new THREE.Vector3(-1, 0, 0), HALF_W - 0.042);

                const hit = new THREE.Vector3();
                if (raycaster.ray.intersectPlane(wallPlane, hit)) {
                    const ny = THREE.MathUtils.clamp(hit.y, 0.45, ROOM_H - 0.35);
                    if (selectedPoster.wall === 'right') {
                        selectedPoster.mesh.position.set(HALF_W - 0.042, ny, THREE.MathUtils.clamp(hit.z, -4.6, 4.6));
                    } else {
                        const pz = selectedPoster.wall === 'front' ? (-HALF_D + 0.032) : (HALF_D - 0.032);
                        selectedPoster.mesh.position.set(THREE.MathUtils.clamp(hit.x, -3.4, 3.4), ny, pz);
                    }
                    selectionBoxes.forEach(b => b.update());
                }
            }
        }
    });

    window.addEventListener('pointerup', () => {
        if ((isDraggingItem || isDraggingPoster) && didMoveDuringDrag) {
            pushHistory();
        }
        isDraggingItem = false;
        isDraggingPoster = false;
        didMoveDuringDrag = false;
        hideAlignmentGuides();
    });
}

function bindKeyboardEvents() {
    window.addEventListener('keydown', (e) => {
        const tag = (e.target && e.target.tagName) || '';
        if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT') return;

        if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'z') {
            e.preventDefault();
            if (e.shiftKey) redo();
            else undo();
            return;
        }
        if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'y') {
            e.preventDefault();
            redo();
            return;
        }

        const key = e.key.toLowerCase();
        if (key === 'x') {
            toggleEditMode();
        } else if (key === 'm') {
            toggleMeasureMode();
        } else if (key === 'r' && (selectedItems.length > 0 || selectedPoster)) {
            rotateSelected(e.shiftKey ? -45 : 45);
        } else if ((e.key === 'Delete' || e.key === 'Backspace') && (selectedItems.length > 0 || selectedPoster)) {
            deleteSelected();
        } else if (e.key === 'Escape') {
            if (measureMode) {
                if (measureStartPoint) {
                    cancelActiveMeasure();
                    document.getElementById('measure-banner-text').textContent = 'Maßband aktiv: Startpunkt anklicken';
                } else {
                    toggleMeasureMode(false);
                }
            } else {
                clearSelection();
            }
        }
    });
}

/* ============================================================================
   UI EVENT BINDINGS
   ============================================================================ */
function bindUIEvents() {
    // Sidebar toggle (iPad Drawer & Desktop Dock)
    document.getElementById('btn-sidebar-toggle').addEventListener('click', toggleSidebar);
    document.getElementById('sidebar-backdrop').addEventListener('click', () => setSidebarOpen(false));

    // Camera presets
    document.querySelectorAll('.cam-btn').forEach(btn => {
        btn.addEventListener('click', () => setCameraPreset(btn.dataset.cam));
    });

    // Multi-select toggle (Touch / iPad)
    document.getElementById('btn-multiselect-toggle').addEventListener('click', () => toggleMultiSelectMode());

    // Undo / Redo
    document.getElementById('btn-undo').addEventListener('click', undo);
    document.getElementById('btn-redo').addEventListener('click', redo);

    // Grid snapping
    document.getElementById('grid-snap-select').addEventListener('change', (e) => {
        gridSnap = Number(e.target.value);
        if (floorGridHelper) {
            helpersGroup.remove(floorGridHelper);
            floorGridHelper = createFloorGrid(gridSnap > 0 ? Math.max(0.25, gridSnap * 5) : 0.5);
            floorGridHelper.visible = gridSnap > 0;
            helpersGroup.add(floorGridHelper);
        }
        showToast(gridSnap > 0 ? `Raster-Snapping: ${Math.round(gridSnap * 100)} cm aktiv` : 'Raster-Snapping deaktiviert');
    });

    // Measure tool
    document.getElementById('btn-measure-toggle').addEventListener('click', () => toggleMeasureMode());
    document.getElementById('btn-clear-measures').addEventListener('click', clearAllMeasurements);
    document.getElementById('btn-clear-measures-banner').addEventListener('click', clearAllMeasurements);
    document.getElementById('btn-exit-measure').addEventListener('click', () => toggleMeasureMode(false));

    // Edit/Camera mode, names, seating, screenshot, export/import
    document.getElementById('btn-mode-toggle').addEventListener('click', toggleEditMode);
    const toggleNamesHandler = () => {
        showNames = !showNames;
        const topBtn = document.getElementById('btn-names-toggle');
        if (topBtn) topBtn.querySelector('span').textContent = showNames ? 'Namen: An' : 'Namen: Aus';
        const sideBtn = document.getElementById('btn-names-toggle-side');
        if (sideBtn) sideBtn.textContent = showNames ? 'Schülernamen: An' : 'Schülernamen: Aus';
    };
    document.getElementById('btn-names-toggle').addEventListener('click', toggleNamesHandler);
    document.getElementById('btn-names-toggle-side').addEventListener('click', toggleNamesHandler);
    document.getElementById('btn-seating').addEventListener('click', openSeatingModal);
    document.getElementById('btn-screenshot').addEventListener('click', takeScreenshot);
    document.getElementById('btn-export').addEventListener('click', exportPlan);
    document.getElementById('btn-export-side').addEventListener('click', exportPlan);
    document.getElementById('import-plan-input').addEventListener('change', importPlan);
    document.getElementById('import-plan-input-side').addEventListener('change', importPlan);

    // Sidebar tabs
    document.querySelectorAll('.tab-btn').forEach(btn => {
        btn.addEventListener('click', () => {
            const tabName = btn.dataset.tab;
            document.querySelectorAll('.tab-panel').forEach(p => p.classList.add('hidden'));
            const target = document.getElementById('tab-' + tabName);
            if (target) target.classList.remove('hidden');
            document.querySelectorAll('.tab-btn').forEach(b => {
                const active = b.dataset.tab === tabName;
                b.className = active
                    ? 'tab-btn py-1.5 text-[11px] font-semibold rounded-lg bg-white text-blue-700 shadow-sm'
                    : 'tab-btn py-1.5 text-[11px] font-semibold rounded-lg text-slate-600 hover:bg-white/70';
            });
        });
    });

    // Add furniture buttons (lädt Modell bei Bedarf sofort nach)
    document.querySelectorAll('.add-btn').forEach(btn => {
        btn.addEventListener('click', async () => {
            const type = btn.dataset.add;
            if (!loadedAssets[type]) {
                showToast(`Lade ${FURNITURE_META[type]?.label || type}…`);
                await loadSingleAsset(type);
            }
            addFurnitureItem(type);
            closeDrawerOnTablet();
        });
    });

    // Global color palette
    document.querySelectorAll('.gcolor-btn').forEach(btn => {
        btn.addEventListener('click', () => recolorCategory(btn.dataset.gcolor));
    });
    document.getElementById('global-color-picker').addEventListener('change', (e) => recolorCategory(e.target.value));

    // Posters tab
    document.querySelectorAll('.din-btn').forEach(btn => {
        btn.addEventListener('click', () => {
            const [w, h] = btn.dataset.din.split(',');
            document.getElementById('poster-w').value = w;
            document.getElementById('poster-h').value = h;
        });
    });
    document.getElementById('poster-file').addEventListener('change', (e) => {
        const f = e.target.files[0];
        if (!f) { pendingPosterImageData = null; return; }
        const r = new FileReader();
        r.onload = () => { pendingPosterImageData = r.result; };
        r.readAsDataURL(f);
    });
    document.getElementById('btn-create-poster').addEventListener('click', () => {
        createPosterFromUI();
        closeDrawerOnTablet();
    });

    // Presets tab
    document.querySelectorAll('.preset-btn').forEach(btn => {
        btn.addEventListener('click', () => {
            applyLayoutPreset(btn.dataset.preset);
            closeDrawerOnTablet();
        });
    });

    // Room boards buttons
    document.querySelectorAll('.board-open-btn').forEach(btn => {
        btn.addEventListener('click', () => openBoardEditor(btn.dataset.board));
    });

    // Right inspector controls
    document.getElementById('btn-insp-close').addEventListener('click', clearSelection);
    document.getElementById('insp-rot-slider').addEventListener('input', (e) => setSelectedRotation(Number(e.target.value), false));
    document.getElementById('insp-rot-slider').addEventListener('change', () => pushHistory());
    document.querySelectorAll('.rot-step-btn').forEach(btn => {
        btn.addEventListener('click', () => rotateSelected(Number(btn.dataset.rot)));
    });
    document.getElementById('insp-height-slider').addEventListener('input', (e) => setSelectedHeight(Number(e.target.value) / 100, false));
    document.getElementById('insp-height-slider').addEventListener('change', () => pushHistory());
    document.querySelectorAll('.h-preset-btn').forEach(btn => {
        btn.addEventListener('click', () => setSelectedHeight(Number(btn.dataset.h), true));
    });
    document.getElementById('insp-scale-slider').addEventListener('input', (e) => setSelectedScale(Number(e.target.value) / 100, false));
    document.getElementById('insp-scale-slider').addEventListener('change', () => pushHistory());
    document.getElementById('btn-distribute').addEventListener('click', distributeSelectedDeviceToDesks);
    document.getElementById('insp-student-name').addEventListener('input', (e) => {
        if (selectedItems.length === 1) selectedItems[0].studentName = e.target.value.trim();
    });
    document.getElementById('insp-student-name').addEventListener('change', () => pushHistory());
    document.querySelectorAll('.scolor-btn').forEach(btn => {
        btn.addEventListener('click', () => setSelectedColor(btn.dataset.scolor, true));
    });
    document.getElementById('insp-color-picker').addEventListener('input', (e) => setSelectedColor(e.target.value, false));
    document.getElementById('insp-color-picker').addEventListener('change', () => pushHistory());
    document.getElementById('insp-poster-shape').addEventListener('change', updateSelectedPosterGeometryOrShape);
    document.getElementById('insp-poster-w').addEventListener('change', updateSelectedPosterGeometryOrShape);
    document.getElementById('insp-poster-h').addEventListener('change', updateSelectedPosterGeometryOrShape);
    document.getElementById('insp-dup-btn').addEventListener('click', duplicateSelected);
    document.getElementById('insp-del-btn').addEventListener('click', deleteSelected);

    // Whiteboard drawing modal
    document.getElementById('btn-board-close-x').addEventListener('click', closeBoardEditor);
    document.getElementById('btn-board-apply').addEventListener('click', closeBoardEditor);
    document.getElementById('tool-pen').addEventListener('click', () => setBoardTool('pen'));
    document.getElementById('tool-eraser').addEventListener('click', () => setBoardTool('eraser'));
    document.getElementById('btn-board-add-text').addEventListener('click', addTextToBoard);
    document.getElementById('btn-board-clear').addEventListener('click', clearCurrentBoard);

    const drawC = document.getElementById('board-draw-canvas');
    const getPos = (ev) => {
        const rect = drawC.getBoundingClientRect();
        return {
            x: (ev.clientX - rect.left) * (drawC.width / rect.width),
            y: (ev.clientY - rect.top) * (drawC.height / rect.height)
        };
    };
    drawC.addEventListener('pointerdown', (ev) => {
        isDrawingBoard = true;
        const p = getPos(ev);
        const ctx = drawC.getContext('2d');
        ctx.beginPath();
        ctx.moveTo(p.x, p.y);
    });
    drawC.addEventListener('pointermove', (ev) => {
        if (!isDrawingBoard) return;
        const p = getPos(ev);
        const ctx = drawC.getContext('2d');
        ctx.lineCap = 'round';
        ctx.lineJoin = 'round';
        ctx.lineWidth = Number(document.getElementById('board-pen-size').value) * (boardTool === 'eraser' ? 3 : 1);
        ctx.strokeStyle = boardTool === 'eraser' ? '#f8fafc' : document.getElementById('board-pen-color').value;
        ctx.lineTo(p.x, p.y);
        ctx.stroke();
    });
    window.addEventListener('pointerup', () => { isDrawingBoard = false; });

    // Seating modal
    document.getElementById('btn-seating-close').addEventListener('click', closeSeatingModal);
    document.getElementById('btn-seating-shuffle').addEventListener('click', shuffleSeatingNames);
    document.getElementById('btn-seating-clear').addEventListener('click', clearAllStudentNames);
}

/* ============================================================================
   RENDER LOOP & BOOTSTRAP
   ============================================================================ */
function animate() {
    requestAnimationFrame(animate);
    camCtrl.update();
    updateWallCutaway();
    updateNameLabels();
    updateMeasureLabels();
    renderer.render(scene, camera);
}

async function bootstrap() {
    initScene();
    bindUIEvents();
    bindViewportEvents();
    bindKeyboardEvents();

    await preloadInitialAssets();
    buildClassroomFromBlender();
    setupInitialClassroom();

    const overlay = document.getElementById('loading-overlay');
    if (overlay) {
        overlay.style.opacity = '0';
        setTimeout(() => overlay.remove(), 250);
    }

    animate();
    preloadRemainingAssetsInBackground();
    showToast('Klassenraum-Planer 3D (Blender PBR) bereit!');
}

bootstrap();
