module unit_e6ed05 (
    input clk,
    input reset_n,
    input din,
    output reg found
);
  reg [3:0] h;
  reg [2:0] cnt;
  wire m = (cnt == 3'd4) && ({h, din} == 5'b01110);
  always @(posedge clk) begin
    if (!reset_n) begin h <= 4'd0; cnt <= 3'd0; found <= 1'b0; end
    else begin
      found <= m;
      if (m) begin h <= 4'd0; cnt <= 3'd0; end
      else begin
        h <= {h[2:0], din};
        if (cnt != 3'd4) cnt <= cnt + 1'b1;
      end
    end
  end
endmodule
