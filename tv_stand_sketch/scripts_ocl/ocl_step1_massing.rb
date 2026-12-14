require 'sketchup.rb'
load 'd:/VibeCodingProjects/SketchUp/tools/furniture_bom/sketchup_ruby/furniture_spec_builder.rb'

module PipClawManagedBuild
  extend self

  SPEC_PATH = 'd:/VibeCodingProjects/SketchUp/tv_stand_sketch/model_spec.json'.freeze

  def build(entities, context)
    model = context['model']
    spec = FurnitureSpecBuilder.load_spec(SPEC_PATH)

    carcass = entities.add_group
    carcass.name = 'TVStand_OCL_Primary_Carcass'
    placed = FurnitureSpecBuilder.place_panels_for_phase(carcass.entities, model, spec, 'massing')

    PipClawManagedProject.register_projection_subject(
      context['phase_group'],
      carcass,
      { 'id' => 'tv_stand_ocl_main', 'role' => 'focal_building' }
    )

    {
      'phase' => 'massing',
      'spec_id' => spec['project_id'],
      'placed_component_panels' => placed.length,
      'carcass_pid' => carcass.persistent_id,
      'panels' => placed
    }
  end
end
