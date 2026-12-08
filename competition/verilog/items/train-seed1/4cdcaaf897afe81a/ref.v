module cell_534a7e_tbl (
    input clk,
    input rst_n,
    input x,
    output [2:0] y
);
  reg [3:0] st;
  reg [2:0] o;
  always @(posedge clk) begin
    if (!rst_n) st <= 4'd0;
    else
      case (st)
        4'd0: case (x) 1'd0: st <= 4'd1; 1'd1: st <= 4'd1; endcase
        4'd1: case (x) 1'd0: st <= 4'd2; 1'd1: st <= 4'd2; endcase
        4'd2: case (x) 1'd0: st <= 4'd3; 1'd1: st <= 4'd3; endcase
        4'd3: case (x) 1'd0: st <= 4'd4; 1'd1: st <= 4'd4; endcase
        4'd4: case (x) 1'd0: st <= 4'd5; 1'd1: st <= 4'd4; endcase
        4'd5: case (x) 1'd0: st <= 4'd6; 1'd1: st <= 4'd6; endcase
        4'd6: case (x) 1'd0: st <= 4'd7; 1'd1: st <= 4'd7; endcase
        4'd7: case (x) 1'd0: st <= 4'd8; 1'd1: st <= 4'd8; endcase
        4'd8: case (x) 1'd0: st <= 4'd9; 1'd1: st <= 4'd9; endcase
        4'd9: case (x) 1'd0: st <= 4'd10; 1'd1: st <= 4'd10; endcase
        4'd10: case (x) 1'd0: st <= 4'd11; 1'd1: st <= 4'd11; endcase
        4'd11: case (x) 1'd0: st <= 4'd0; 1'd1: st <= 4'd0; endcase
        default: st <= 4'd0;
      endcase
  end
  always @* begin
    case (st)
      4'd0: o = 3'd1;
      4'd1: o = 3'd1;
      4'd2: o = 3'd1;
      4'd3: o = 3'd1;
      4'd4: o = 3'd1;
      4'd5: o = 3'd2;
      4'd6: o = 3'd2;
      4'd7: o = 3'd2;
      4'd8: o = 3'd4;
      4'd9: o = 3'd4;
      4'd10: o = 3'd4;
      4'd11: o = 3'd4;
      default: o = 3'd0;
    endcase
  end
  assign y = o;
endmodule

module cell_534a7e (
    input clk,
    input rst_n,
    input req,
    output [2:0] light
);
  wire [0:0] x_w = {req};
  wire [2:0] y_w;
  cell_534a7e_tbl u_tbl (.clk(clk), .rst_n(rst_n), .x(x_w), .y(y_w));
  assign {light} = y_w;
endmodule
