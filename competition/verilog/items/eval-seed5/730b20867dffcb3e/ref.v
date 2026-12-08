module engine_4c9162 (
    input clk,
    input reset,
    input din,
    output reg found
);
  reg [1:0] h;
  reg [1:0] cnt;
  wire m = (cnt == 2'd2) && ({h, din} == 3'b111);
  always @(posedge clk) begin
    if (reset) begin h <= 2'd0; cnt <= 2'd0; found <= 1'b0; end
    else begin
      found <= m;
      if (m) begin h <= 2'd0; cnt <= 2'd0; end
      else begin
        h <= {h[0:0], din};
        if (cnt != 2'd2) cnt <= cnt + 1'b1;
      end
    end
  end
endmodule
