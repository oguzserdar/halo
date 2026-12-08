module path_1e3b99 (
    input clk,
    input reset_n,
    input enable,
    output reg [3:0] value,
    output tick
);
  reg t;
  wire last = (value == 4'd0);
  always @(posedge clk) begin
    if (!reset_n) begin value <= 4'd10; t <= 1'b0; end
    else begin
      t <= enable && last;
      if (enable) value <= last ? 4'd10 : value - 1'b1;
    end
  end
  assign tick = t;
endmodule
