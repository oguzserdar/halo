module engine_a89bf9 (
    input clk,
    input reset_n,
    input din,
    output reg found
);
  reg [5:0] h;
  reg [2:0] cnt;
  wire m = (cnt == 3'd6) && ({h, din} == 7'b1011000);
  always @(posedge clk) begin
    if (!reset_n) begin h <= 6'd0; cnt <= 3'd0; found <= 1'b0; end
    else begin
      found <= m;
      if (m) begin h <= 6'd0; cnt <= 3'd0; end
      else begin
        h <= {h[4:0], din};
        if (cnt != 3'd6) cnt <= cnt + 1'b1;
      end
    end
  end
endmodule
