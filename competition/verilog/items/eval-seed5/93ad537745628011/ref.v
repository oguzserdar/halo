module block_e499ec (
    input clk,
    input reset_n,
    input din,
    output reg found
);
  reg [2:0] h;
  reg [1:0] cnt;
  wire m = (cnt == 2'd3) && ({h, din} == 4'b0101);
  always @(posedge clk) begin
    if (!reset_n) begin h <= 3'd0; cnt <= 2'd0; found <= 1'b0; end
    else begin
      found <= m;
      if (m) begin h <= 3'd0; cnt <= 2'd0; end
      else begin
        h <= {h[1:0], din};
        if (cnt != 2'd3) cnt <= cnt + 1'b1;
      end
    end
  end
endmodule
