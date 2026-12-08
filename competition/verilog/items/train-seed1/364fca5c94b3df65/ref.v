module stage_cf103a (
    input clk,
    input reset,
    input enable,
    output reg [3:0] value,
    output tick
);
  reg t;
  wire last = (value == 4'd11);
  always @(posedge clk) begin
    if (reset) begin value <= 4'd0; t <= 1'b0; end
    else begin
      t <= enable && last;
      if (enable) value <= last ? 4'd0 : value + 1'b1;
    end
  end
  assign tick = t;
endmodule
