require 'sketchup.rb'
load 'd:/VibeCodingProjects/SketchUp/tools/furniture_bom/sketchup_ruby/furniture_spec_builder.rb'

module PipClawManagedBuild
  extend self

  SPEC_PATH = 'd:/VibeCodingProjects/SketchUp/tv_stand_sketch/model_spec.json'.freeze

  def build(entities, context)
    model = context['model']
    phase = context['phase_group']
    spec = FurnitureSpecBuilder.load_spec(SPEC_PATH)

    hw_grp = entities.add_group
    hw_grp.name = 'TVStand_OCL_Slides_And_Pins'
    placed = FurnitureSpecBuilder.place_hardware_for_phase(hw_grp.entities, model, spec, 'variants')

    if PipClawManagedProject.respond_to?(:register_variant)
      PipClawManagedProject.register_variant(
        phase,
        hw_grp,
        {
          'id' => 'ocl_slides_and_shelf_pins',
          'kind' => 'telescopic_slides_and_shelf_pins',
          'source_cue' => '350 mm telescopic slides in exact 13 mm side clearances and 4 steel shelf support pins'
        }
      )
    end

    {
      'hardware_placed' => placed.length,
      'variant_pid' => hw_grp.persistent_id
    }
  end
end
