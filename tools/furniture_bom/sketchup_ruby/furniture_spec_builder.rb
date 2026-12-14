require 'json'
require 'sketchup.rb'

# Reusable OpenCutList-compatible SketchUp builder driven by furniture_spec v1 JSON.
# Every panel is built as a right-handed ComponentInstance with local axes:
#   local X = length along grain (mm)
#   local Y = width across grain (mm)
#   local Z = thickness (mm)
# Native OpenCutList material attributes ('ladb_opencutlist') and edge-face painting
# are applied automatically, along with 'furniture_bom' metadata for readback.
module FurnitureSpecBuilder
  extend self

  OCL_DICT = 'ladb_opencutlist'.freeze
  BOM_DICT = 'furniture_bom'.freeze

  MATERIAL_CATALOG = {
    # <raspil-decors-start>
    'egger_w908_18'  => { 'name' => 'Egger W908 ST2 White Basic 18mm',         'rgb' => [246, 247, 248], 'thickness' => '18mm', 'std_sizes' => '2800mm x 2070mm', 'grained' => false },
    'egger_w1000_18' => { 'name' => 'Egger W1000 ST9 White Premium 18mm',      'rgb' => [250, 249, 246], 'thickness' => '18mm', 'std_sizes' => '2800mm x 2070mm', 'grained' => false },
    'egger_u708_18'  => { 'name' => 'Egger U708 ST9 Light Grey 18mm',          'rgb' => [215, 215, 210], 'thickness' => '18mm', 'std_sizes' => '2800mm x 2070mm', 'grained' => false },
    'egger_u999_18'  => { 'name' => 'Egger U999 ST2 Black 18mm',               'rgb' => [38, 40, 42],    'thickness' => '18mm', 'std_sizes' => '2800mm x 2070mm', 'grained' => false },
    'egger_h1145_18' => { 'name' => 'Egger H1145 ST10 Oak Bardolino 18mm',     'rgb' => [196, 158, 116], 'thickness' => '18mm', 'std_sizes' => '2800mm x 2070mm', 'grained' => true },
    'egger_h3734_18' => { 'name' => 'Egger H3734 ST9 Walnut Dijon 18mm',       'rgb' => [141, 104, 73],  'thickness' => '18mm', 'std_sizes' => '2800mm x 2070mm', 'grained' => true },
    'egger_u732_18'  => { 'name' => 'Egger U732 ST9 Dusty Grey 18mm',          'rgb' => [139, 141, 142], 'thickness' => '18mm', 'std_sizes' => '2800mm x 2070mm', 'grained' => false },
    'egger_u702_18'  => { 'name' => 'Egger U702 ST9 Cashmere Grey 18mm',       'rgb' => [201, 191, 183], 'thickness' => '18mm', 'std_sizes' => '2800mm x 2070mm', 'grained' => false },
    'egger_h1277_18' => { 'name' => 'Egger H1277 ST9 Acacia Lakeland 18mm',    'rgb' => [203, 179, 147], 'thickness' => '18mm', 'std_sizes' => '2800mm x 2070mm', 'grained' => true },
    'egger_h3860_18' => { 'name' => 'Egger H3860 ST9 Maple Champagne 18mm',    'rgb' => [223, 201, 166], 'thickness' => '18mm', 'std_sizes' => '2800mm x 2070mm', 'grained' => true },
    'egger_h1487_18' => { 'name' => 'Egger H1487 ST22 Fir Bramberg 18mm',      'rgb' => [157, 125, 92],  'thickness' => '18mm', 'std_sizes' => '2800mm x 2070mm', 'grained' => true },
    'egger_h1113_18' => { 'name' => 'Egger H1113 ST10 Oak Kansas Brown 18mm',  'rgb' => [124, 94, 68],   'thickness' => '18mm', 'std_sizes' => '2800mm x 2070mm', 'grained' => true },
    'egger_h3398_18' => { 'name' => 'Egger H3398 ST12 Oak Kendal Cognac 18mm', 'rgb' => [154, 107, 67],  'thickness' => '18mm', 'std_sizes' => '2800mm x 2070mm', 'grained' => true },
    'egger_h3433_18' => { 'name' => 'Egger H3433 ST22 Pine Aland Polar 18mm',  'rgb' => [231, 225, 214], 'thickness' => '18mm', 'std_sizes' => '2800mm x 2070mm', 'grained' => true },
    'egger_h1401_18' => { 'name' => 'Egger H1401 ST22 Pine Cascina 18mm',      'rgb' => [221, 212, 196], 'thickness' => '18mm', 'std_sizes' => '2800mm x 2070mm', 'grained' => true },
    'egger_h3430_18' => { 'name' => 'Egger H3430 ST22 Pine Aland White 18mm',  'rgb' => [239, 236, 230], 'thickness' => '18mm', 'std_sizes' => '2800mm x 2070mm', 'grained' => true },
    'egger_h1199_18' => { 'name' => 'Egger H1199 ST12 Oak Thermo Dark 18mm',   'rgb' => [61, 50, 44],    'thickness' => '18mm', 'std_sizes' => '2800mm x 2070mm', 'grained' => true },
    'egger_f186_18'  => { 'name' => 'Egger F186 ST9 Concrete Chicago 18mm',    'rgb' => [182, 184, 182], 'thickness' => '18mm', 'std_sizes' => '2800mm x 2070mm', 'grained' => false },
    'egger_h3303_18' => { 'name' => 'Egger H3303 ST10 Oak Hamilton 18mm',      'rgb' => [185, 142, 92],  'thickness' => '18mm', 'std_sizes' => '2800mm x 2070mm', 'grained' => true },
    'egger_h3730_18' => { 'name' => 'Egger H3730 ST10 Oak Hickory 18mm',       'rgb' => [194, 155, 108], 'thickness' => '18mm', 'std_sizes' => '2800mm x 2070mm', 'grained' => true },
    'egger_h3331_18' => { 'name' => 'Egger H3331 ST10 Oak Nebraska 18mm',      'rgb' => [173, 132, 87],  'thickness' => '18mm', 'std_sizes' => '2800mm x 2070mm', 'grained' => true },
    # <raspil-decors-end>
    'hdf_white_4'    => { 'name' => 'HDF 4mm White Cream',                     'rgb' => [234, 224, 208], 'thickness' => '4mm',  'std_sizes' => '2800mm x 2070mm', 'grained' => false }
  }.freeze

  EDGE_CATALOG = {
    '0.4/22' => { 'name' => 'Edge_PVC_0.4x22', 'thickness' => '0.4mm', 'width' => '22mm', 'rgb' => [170, 134, 96] },
    '1/22'   => { 'name' => 'Edge_PVC_1x22',   'thickness' => '1mm',   'width' => '22mm', 'rgb' => [176, 140, 102] },
    '2/22'   => { 'name' => 'Edge_PVC_2x22',   'thickness' => '2mm',   'width' => '22mm', 'rgb' => [186, 148, 108] },
    '2/42'   => { 'name' => 'Edge_PVC_2x42',   'thickness' => '2mm',   'width' => '42mm', 'rgb' => [172, 132, 92] }
  }.freeze

  def load_spec(spec_path)
    JSON.parse(File.read(spec_path, encoding: 'UTF-8'))
  end

  def ensure_layer(model, name)
    model.layers[name] || model.layers.add(name)
  end

  def ensure_sheet_material(model, material_id)
    meta = MATERIAL_CATALOG.fetch(material_id)
    name = meta['name']
    mat = model.materials[name] || model.materials.add(name)
    mat.color = Sketchup::Color.new(*meta['rgb'])
    # OpenCutList TYPE_SHEET_GOOD = 2
    mat.set_attribute(OCL_DICT, 'type', 2)
    mat.set_attribute(OCL_DICT, 'thickness', '0mm')
    mat.set_attribute(OCL_DICT, 'std_thicknesses', meta['thickness'])
    mat.set_attribute(OCL_DICT, 'std_sizes', meta['std_sizes'])
    mat.set_attribute(OCL_DICT, 'length_increase', '0mm')
    mat.set_attribute(OCL_DICT, 'width_increase', '0mm')
    mat.set_attribute(OCL_DICT, 'thickness_increase', '0mm')
    mat.set_attribute(OCL_DICT, 'grained', meta['grained'])
    mat.set_attribute(OCL_DICT, 'edge_decremented', false)
    mat
  end

  def ensure_edge_material(model, edge_code, material_id)
    return nil if edge_code.nil? || edge_code == 'none'
    emeta = EDGE_CATALOG.fetch(edge_code)
    smeta = MATERIAL_CATALOG.fetch(material_id)
    suffix = "_#{material_id}"
    name = "#{emeta['name']}#{suffix}"
    mat = model.materials[name] || model.materials.add(name)
    # Match sheet tone closely so visual appearance stays crisp and realistic while preserving OCL Edge identity
    rgb = smeta['rgb'].map { |c| [[c - 10, 0].max, 255].min }
    mat.color = Sketchup::Color.new(*rgb)
    # OpenCutList TYPE_EDGE = 4
    mat.set_attribute(OCL_DICT, 'type', 4)
    mat.set_attribute(OCL_DICT, 'thickness', emeta['thickness'])
    mat.set_attribute(OCL_DICT, 'std_widths', emeta['width'])
    mat.set_attribute(OCL_DICT, 'std_lengths', '75m')
    mat.set_attribute(OCL_DICT, 'edge_decremented', true)
    mat.set_attribute(OCL_DICT, 'grained', false)
    mat
  end

  def ensure_hardware_material(model, name, rgb)
    mat = model.materials[name] || model.materials.add(name)
    mat.color = Sketchup::Color.new(*rgb)
    # OpenCutList TYPE_HARDWARE = 5
    mat.set_attribute(OCL_DICT, 'type', 5)
    mat
  end

  def ensure_visual_material(model, name, rgb)
    mat = model.materials[name] || model.materials.add(name)
    mat.color = Sketchup::Color.new(*rgb)
    mat
  end

  def axis_vector(axis_name)
    case axis_name.to_s.downcase
    when 'x', '+x' then Geom::Vector3d.new(1, 0, 0)
    when '-x'      then Geom::Vector3d.new(-1, 0, 0)
    when 'y', '+y' then Geom::Vector3d.new(0, 1, 0)
    when '-y'      then Geom::Vector3d.new(0, -1, 0)
    when 'z', '+z' then Geom::Vector3d.new(0, 0, 1)
    when '-z'      then Geom::Vector3d.new(0, 0, -1)
    else raise ArgumentError, "Invalid axis: #{axis_name}"
    end
  end

  # Builds a strictly right-handed (det = +1) transformation mapping local box
  # [0..L, 0..W, 0..T] into exact world AABB [ox..ox+spanX, oy..oy+spanY, oz..oz+spanZ].
  def build_rhs_transform(origin_mm, axes, thickness_z_mm)
    xv = axis_vector(axes[0])
    yv = axis_vector(axes[1])
    zv_desired = axis_vector(axes[2])
    zv_rhs = xv.cross(yv)

    ox, oy, oz = origin_mm.map { |v| v.to_f.mm }
    if zv_rhs.dot(zv_desired) < 0
      # Flip local Z to preserve det=+1 and shift origin by +T along desired Z axis
      shift = Geom::Vector3d.new(
        zv_desired.x * thickness_z_mm.to_f.mm,
        zv_desired.y * thickness_z_mm.to_f.mm,
        zv_desired.z * thickness_z_mm.to_f.mm
      )
      orig = Geom::Point3d.new(ox + shift.x, oy + shift.y, oz + shift.z)
      Geom::Transformation.axes(orig, xv, yv, zv_rhs)
    else
      orig = Geom::Point3d.new(ox, oy, oz)
      Geom::Transformation.axes(orig, xv, yv, zv_rhs)
    end
  end

  # Creates (or reuses) a ComponentDefinition for one logical panel in canonical local axes:
  # X = length_x_mm (grain), Y = width_y_mm, Z = thickness_z_mm.
  # Paints edge faces (y=0 -> x1, y=W -> x2, x=0 -> y1, x=L -> y2) with OCL Edge materials.
  def ensure_panel_definition(model, panel, apply_edges: true)
    suffix = apply_edges ? '' : '_Layer2'
    def_name = "#{panel['code']}_#{panel['name'].gsub(/[^\p{L}\p{N}_-]+/, '_')}#{suffix}"
    existing = model.definitions[def_name]
    return existing if existing && existing.entities.length > 0

    defn = existing || model.definitions.add(def_name)
    de = defn.entities
    de.clear! if de.length > 0

    lx = panel['length_x_mm'].to_f
    wy = panel['width_y_mm'].to_f
    tz = panel['thickness_z_mm'].to_f
    mat_id = panel['material_id']
    edges = panel['edges'] || {}

    face = de.add_face(
      Geom::Point3d.new(0, 0, 0),
      Geom::Point3d.new(lx.mm, 0, 0),
      Geom::Point3d.new(lx.mm, wy.mm, 0),
      Geom::Point3d.new(0, wy.mm, 0)
    )
    raise "Failed to build base face for #{def_name}" unless face
    face.pushpull(face.normal.z < 0 ? -tz.mm : tz.mm)

    if apply_edges
      edge_x1 = ensure_edge_material(model, edges['x1'] || 'none', mat_id)
      edge_x2 = ensure_edge_material(model, edges['x2'] || 'none', mat_id)
      edge_y1 = ensure_edge_material(model, edges['y1'] || 'none', mat_id)
      edge_y2 = ensure_edge_material(model, edges['y2'] || 'none', mat_id)

      de.grep(Sketchup::Face).each do |f|
        n = f.normal
        if n.y < -0.9 && edge_x1
          f.material = edge_x1
        elsif n.y > 0.9 && edge_x2
          f.material = edge_x2
        elsif n.x < -0.9 && edge_y1
          f.material = edge_y1
        elsif n.x > 0.9 && edge_y2
          f.material = edge_y2
        end
      end
    end

    # Store structured BOM metadata on definition
    defn.set_attribute(BOM_DICT, 'code', panel['code'])
    defn.set_attribute(BOM_DICT, 'name', panel['name'])
    defn.set_attribute(BOM_DICT, 'role', panel['role'])
    defn.set_attribute(BOM_DICT, 'material_id', mat_id)
    defn.set_attribute(BOM_DICT, 'length_x_mm', lx)
    defn.set_attribute(BOM_DICT, 'width_y_mm', wy)
    defn.set_attribute(BOM_DICT, 'thickness_z_mm', tz)
    defn.set_attribute(BOM_DICT, 'gluing36', !!panel['gluing36'])
    defn.set_attribute(BOM_DICT, 'edge_x1', apply_edges ? (edges['x1'] || 'none') : 'none')
    defn.set_attribute(BOM_DICT, 'edge_x2', apply_edges ? (edges['x2'] || 'none') : 'none')
    defn.set_attribute(BOM_DICT, 'edge_y1', apply_edges ? (edges['y1'] || 'none') : 'none')
    defn.set_attribute(BOM_DICT, 'edge_y2', apply_edges ? (edges['y2'] || 'none') : 'none')
    defn.description = "#{panel['code']}: #{panel['name']} (#{lx.round(1)}x#{wy.round(1)}x#{tz.round(1)} mm)"

    defn
  end

  def place_panels_for_phase(entities, model, spec, phase_name, filter_codes: nil)
    layer_panels = ensure_layer(model, 'Furniture_Panels')
    placed = []

    spec['panels'].each do |panel|
      next if filter_codes && !filter_codes.include?(panel['code'])
      sheet_mat = ensure_sheet_material(model, panel['material_id'])

      (panel['placements'] || []).each do |pl|
        next unless pl['phase'] == phase_name
        layer_idx = (pl['layer_index'] || 1).to_i
        apply_edges = !(panel['gluing36'] && layer_idx == 2)
        defn = ensure_panel_definition(model, panel, apply_edges: apply_edges)
        tr = build_rhs_transform(pl['origin_mm'], pl['axes'], panel['thickness_z_mm'])
        inst = entities.add_instance(defn, tr)
        inst.name = "#{panel['code']}_#{pl['instance_id']}"
        inst.material = sheet_mat
        inst.layer = layer_panels
        inst.set_attribute(BOM_DICT, 'code', panel['code'])
        inst.set_attribute(BOM_DICT, 'instance_id', pl['instance_id'])
        inst.set_attribute(BOM_DICT, 'layer_index', layer_idx)
        placed << { 'code' => panel['code'], 'instance_id' => pl['instance_id'], 'pid' => inst.persistent_id }
      end
    end
    placed
  end

  def ensure_hardware_box_definition(model, def_name, size_mm, hw_item)
    existing = model.definitions[def_name]
    return existing if existing && existing.entities.length > 0
    defn = existing || model.definitions.add(def_name)
    de = defn.entities
    de.clear! if de.length > 0
    sx, sy, sz = size_mm.map(&:to_f)
    face = de.add_face(
      Geom::Point3d.new(0, 0, 0),
      Geom::Point3d.new(sx.mm, 0, 0),
      Geom::Point3d.new(sx.mm, sy.mm, 0),
      Geom::Point3d.new(0, sy.mm, 0)
    )
    face.pushpull(face.normal.z < 0 ? -sz.mm : sz.mm)
    defn.set_attribute(BOM_DICT, 'code', hw_item['code'])
    defn.set_attribute(BOM_DICT, 'name', hw_item['name'])
    defn.set_attribute(BOM_DICT, 'role', 'hardware')
    defn.description = "#{hw_item['code']}: #{hw_item['name']} (#{hw_item['spec']})"
    defn
  end

  def place_hardware_for_phase(entities, model, spec, phase_name)
    layer_hw = ensure_layer(model, 'Furniture_Hardware')
    placed = []
    (spec['hardware'] || []).each do |hw|
      (hw['placements_3d'] || []).each_with_index do |pl, idx|
        next unless (pl['phase'] || 'variants') == phase_name
        rgb = pl['rgb'] || [140, 146, 154]
        mat_name = pl['material_name'] || "Hardware_#{hw['code']}"
        hmat = ensure_hardware_material(model, mat_name, rgb)
        def_name = pl['definition_name'] || "#{hw['code']}_Part_#{idx + 1}"
        defn = ensure_hardware_box_definition(model, def_name, pl['size_mm'], hw)
        ox, oy, oz = pl['origin_mm'].map { |v| v.to_f.mm }
        inst = entities.add_instance(defn, Geom::Transformation.translation([ox, oy, oz]))
        inst.name = pl['name'] || "#{hw['code']}_#{idx + 1}"
        inst.material = hmat
        inst.layer = layer_hw
        inst.set_attribute(BOM_DICT, 'code', hw['code'])
        inst.set_attribute(BOM_DICT, 'role', 'hardware')
        placed << { 'code' => hw['code'], 'name' => inst.name, 'pid' => inst.persistent_id }
      end
    end
    placed
  end

  def place_visual_only_for_phase(entities, model, g, spec, phase_name)
    layer_vis = ensure_layer(model, 'Visual_Only')
    placed = []
    (spec['visual_only'] || []).each do |v|
      next unless (v['phase'] || 'facade_detail') == phase_name
      vmat = ensure_visual_material(model, "Visual_#{v['name']}", v['rgb'])
      grp = g.box(entities, v['name'], v['origin_mm'], v['size_mm'], vmat)
      grp.layer = layer_vis
      grp.set_attribute(BOM_DICT, 'role', 'visual_only')
      placed << { 'name' => v['name'], 'pid' => grp.persistent_id }
    end
    placed
  end
end
