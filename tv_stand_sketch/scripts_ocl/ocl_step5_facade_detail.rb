require 'sketchup.rb'
load 'd:/VibeCodingProjects/SketchUp/tools/furniture_bom/sketchup_ruby/furniture_spec_builder.rb'

module PipClawManagedBuild
  extend self

  SPEC_PATH = 'd:/VibeCodingProjects/SketchUp/tv_stand_sketch/model_spec.json'.freeze

  def build(entities, context)
    g = context['geometry']
    model = context['model']
    phase = context['phase_group']
    spec = FurnitureSpecBuilder.load_spec(SPEC_PATH)

    detail = entities.add_group
    detail.name = 'TVStand_OCL_Details_And_Visual_Reveals'

    # 1. Rear corner L-brackets (Hardware layer + OCL TYPE_HARDWARE)
    hw_placed = FurnitureSpecBuilder.place_hardware_for_phase(detail.entities, model, spec, 'facade_detail')

    # 2. Hollow handle mounting escutcheons (Hardware layer + OCL TYPE_HARDWARE)
    esc_mat = FurnitureSpecBuilder.ensure_hardware_material(model, 'Hardware_H01_Escutcheon', [110, 116, 124])
    hw_layer = FurnitureSpecBuilder.ensure_layer(model, 'Furniture_Hardware')
    [504, 654, 1036, 1186].each_with_index do |px, idx|
      outer = [[px - 2, 331], [px + 12, 331], [px + 12, 343], [px - 2, 343]]
      hole  = [[px, 333], [px + 10, 333], [px + 10, 341], [px, 341]]
      eg = g.profile_with_holes(detail.entities, "H01_Escutcheon_#{idx + 1}", outer, [hole], 2.0, 'xz', 0.0, esc_mat)
      eg.layer = hw_layer
      eg.set_attribute(FurnitureSpecBuilder::BOM_DICT, 'role', 'visual_only')
    end

    # 3. Shadow-gap visual reveal strips on dedicated 'Visual_Only' layer (excluded from BOM/OpenCutList)
    vis_placed = FurnitureSpecBuilder.place_visual_only_for_phase(detail.entities, model, g, spec, 'facade_detail')

    item = PipClawManagedProject.register_unique_detail(
      phase,
      detail,
      {
        'id' => 'ocl_finishing_details',
        'kind' => 'brackets_escutcheons_and_visual_reveals',
        'source_cue' => 'crisp drawer dividing seams on Visual_Only tag, handle escutcheons, and rear corner brackets',
        'host' => 'lower_cabinet_1100x400'
      }
    )

    {
      'hardware_details' => hw_placed.length,
      'visual_only_strips' => vis_placed.length,
      'unique_details' => [item]
    }
  end
end
