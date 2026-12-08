module path_e97cfe (
    input clk,
    input reset,
    input enable,
    output reg [2:0] value,
    output tick
);
  reg t;
  wire last = (value == 3'd5);
  always @(posedge clk) begin
    if (reset) begin value <= 3'd0; t <= 1'b0; end
    else begin
      t <= enable && last;
      if (enable) value <= last ? 3'd0 : value + 1'b1;
    end
  end
  assign tick = t;
endmodule
