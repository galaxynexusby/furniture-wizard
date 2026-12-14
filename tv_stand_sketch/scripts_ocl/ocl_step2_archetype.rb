require 'sketchup.rb'
load 'd:/VibeCodingProjects/SketchUp/tools/furniture_bom/sketchup_ruby/furniture_spec_builder.rb'

module PipClawManagedBuild
  extend self

  SPEC_PATH = 'd:/VibeCodingProjects/SketchUp/tv_stand_sketch/model_spec.json'.freeze

  def find_panel(spec, code)
    spec['panels'].find { |p| p['code'] == code } || raise("Panel #{code} not found in spec")
  end

  def find_hw(spec, code)
    spec['hardware'].find { |h| h['code'] == code } || raise("Hardware #{code} not found in spec")
  end

  def add_local_panel(de, model, panel, origin_mm, axes, inst_name)
    defn = FurnitureSpecBuilder.ensure_panel_definition(model, panel, apply_edges: true)
    sheet_mat = FurnitureSpecBuilder.ensure_sheet_material(model, panel['material_id'])
    tr = FurnitureSpecBuilder.build_rhs_transform(origin_mm, axes, panel['thickness_z_mm'])
    inst = de.add_instance(defn, tr)
    inst.name = inst_name
    inst.material = sheet_mat
    inst.layer = FurnitureSpecBuilder.ensure_layer(model, 'Furniture_Panels')
    inst.set_attribute(FurnitureSpecBuilder::BOM_DICT, 'code', panel['code'])
    inst.set_attribute(FurnitureSpecBuilder::BOM_DICT, 'instance_id', inst_name)
    inst.set_attribute(FurnitureSpecBuilder::BOM_DICT, 'layer_index', 1)
    inst
  end

  def build(entities, context)
    g = context['geometry']
    model = context['model']
    phase = context['phase_group']
    spec = FurnitureSpecBuilder.load_spec(SPEC_PATH)

    p_f01 = find_panel(spec, 'F01')
    p_d01 = find_panel(spec, 'D01')
    p_d02 = find_panel(spec, 'D02')
    p_b02 = find_panel(spec, 'B02')
    hw_h01 = find_hw(spec, 'H01')

    # Archetype 1: Reusable Inset Drawer Front + Bar Handle (528x18x360 mm)
    front_def = model.definitions['TVStand_OCL_Drawer_Front'] || model.definitions.add('TVStand_OCL_Drawer_Front')
    front_def.entities.clear! if front_def.entities.length > 0
    add_local_panel(front_def.entities, model, p_f01, [0, 0, 0], %w[x z y], 'F01_Front')

    handle_mat = FurnitureSpecBuilder.ensure_hardware_material(model, 'Hardware_H01_Handle', [110, 116, 124])
    hw_layer = FurnitureSpecBuilder.ensure_layer(model, 'Furniture_Hardware')
    post_def = FurnitureSpecBuilder.ensure_hardware_box_definition(model, 'H01_Post', [10, 16, 8], hw_h01)
    bar_def  = FurnitureSpecBuilder.ensure_hardware_box_definition(model, 'H01_Bar',  [180, 8, 10], hw_h01)
    [
      ['H01_Post_L', post_def, [184, -16, 313]],
      ['H01_Post_R', post_def, [334, -16, 313]],
      ['H01_Bar',    bar_def,  [174, -24, 312]]
    ].each do |nm, df, org|
      hi = front_def.entities.add_instance(df, g.translation_mm(org))
      hi.name = nm
      hi.material = handle_mat
      hi.layer = hw_layer
      hi.set_attribute(FurnitureSpecBuilder::BOM_DICT, 'code', 'H01')
      hi.set_attribute(FurnitureSpecBuilder::BOM_DICT, 'role', 'hardware')
    end

    left_front = entities.add_instance(front_def, g.translation_mm([320, 2, 20]))
    left_front.name = 'TVStand_OCL_Drawer_Front_Left'

    # Archetype 2: Reusable Drawer Box Assembly (497x350x195 mm + 495x348x4 HDF bottom)
    # Exact 13 mm slide clearances on BOTH left and right sides of each 523 mm drawer cavity!
    box_def = model.definitions['TVStand_OCL_Drawer_Box'] || model.definitions.add('TVStand_OCL_Drawer_Box')
    box_def.entities.clear! if box_def.entities.length > 0
    add_local_panel(box_def.entities, model, p_d01, [0, 0, 4],     %w[y z x], 'D01_Side_L')
    add_local_panel(box_def.entities, model, p_d01, [479, 0, 4],   %w[y z x], 'D01_Side_R')
    add_local_panel(box_def.entities, model, p_d02, [18, 0, 4],    %w[x z y], 'D02_Front_Inner')
    add_local_panel(box_def.entities, model, p_d02, [18, 332, 4],  %w[x z y], 'D02_Back_Inner')
    add_local_panel(box_def.entities, model, p_b02, [1, 1, 0],     %w[x y z], 'B02_Bottom_HDF')

    left_box = entities.add_instance(box_def, g.translation_mm([331, 20, 31]))
    left_box.name = 'TVStand_OCL_Drawer_Box_Left'

    PipClawManagedProject.register_archetype(
      phase,
      left_front,
      {
        'id' => 'ocl_drawer_front',
        'family' => 'inset_drawer_front_with_handle',
        'source_cue' => '528x360x18 mm inset satin-white drawer front with centered 180 mm bar pull'
      }
    )
    PipClawManagedProject.register_archetype(
      phase,
      left_box,
      {
        'id' => 'ocl_drawer_box',
        'family' => 'drawer_box_497x350',
        'source_cue' => '497x350x195 mm drawer box with 4 mm HDF bottom and exact 13 mm side slide clearances'
      }
    )
    PipClawManagedProject.register_visible_detail(
      phase,
      {
        'id' => 'ocl_inset_drawer_pair',
        'kind' => 'inset_drawer_front_and_box',
        'source_cue' => 'two identical inset drawer fronts with top bar handles and factory-spec 497 mm drawer boxes',
        'instances' => 2,
        'prototype' => 'ocl_drawer_front',
        'host' => 'lower_cabinet_1100x400'
      }
    )

    {
      'archetypes' => ['ocl_drawer_front', 'ocl_drawer_box'],
      'left_front_pid' => left_front.persistent_id,
      'left_box_pid' => left_box.persistent_id
    }
  end
end
